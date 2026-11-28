# ============================================================
# engine.py - the detection logic (shared by main.py and gui.py)
# Pure Python, no OS-specific code: works on Windows, macOS, Linux.
#
# All language rules (keywords, patterns, colours, extensions, samples)
# live in languages.json - add a language there, no Python change needed.
# ============================================================

import ast
import json
import re
import warnings as _warnings
from pathlib import Path

ENGINE_VERSION = "3.0"
RULES_FILE = Path(__file__).with_name("languages.json")
NOT_CODE_LABELS = ("Unknown", "Not sure", "Not code")


class RulesError(Exception):
    """languages.json is missing or has a mistake (the message says where)."""


# ============================================================
# 1) LOAD THE RULES (languages.json)
# ============================================================

def _compile_flags(text):
    flags = 0
    for ch in text or "":
        flags |= {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}[ch]
    return flags


def load_rules(path=RULES_FILE):
    """Read + validate the rules file. Returns a dict used to fill the module globals."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except OSError as err:
        raise RulesError(f"Cannot read rules file {path}: {err}")
    except ValueError as err:
        raise RulesError(f"{path} is not valid JSON: {err}")

    if not isinstance(raw.get("languages"), dict) or not raw["languages"]:
        raise RulesError("languages.json needs a non-empty 'languages' object")

    settings = dict(raw.get("settings", {}))
    needed = ("min_score", "extension_bonus", "extension_bonus_shared", "shebang_bonus",
              "pattern_max_hits", "low_margin", "medium_margin", "low_score", "high_score",
              "prose_stopword_ratio", "prose_symbol_ratio", "prose_min_words", "max_chars")
    for key in needed:
        if key not in settings:
            raise RulesError(f"languages.json: settings.{key} is missing")

    info, keywords, patterns = {}, {}, {}
    for name, block in raw["languages"].items():
        if not isinstance(block.get("keywords"), dict):
            raise RulesError(f"Language '{name}': 'keywords' must be an object")
        for word, pts in block["keywords"].items():
            if not isinstance(pts, (int, float)) or isinstance(pts, bool):
                raise RulesError(f"Language '{name}': keyword '{word}' needs a number")
        info[name] = {
            "color": block.get("color", "#888888"),
            "short": block.get("short", name),
            "extensions": [e.lower() for e in block.get("extensions", [])],
            "shebang": [s.lower() for s in block.get("shebang", [])],
            "uses_braces": bool(block.get("uses_braces", False)),
            "uses_indent": bool(block.get("uses_indent", False)),
            "case_insensitive": bool(block.get("case_insensitive", False)),
            "single_quote_strings": bool(block.get("single_quote_strings", True)),
            "sample": block.get("sample", ""),
        }
        keywords[name] = {w: p for w, p in block["keywords"].items() if p}      # 0 points = ignored
        compiled = []
        for i, pat in enumerate(block.get("patterns", [])):
            where = f"Language '{name}', pattern #{i + 1}"
            if "desc" not in pat or "points" not in pat:
                raise RulesError(f"{where}: needs 'desc' and 'points'")
            entry = {"desc": pat["desc"], "points": pat["points"],
                     "max": pat.get("max", settings["pattern_max_hits"])}
            if "tokens" in pat:
                if not pat["tokens"]:
                    raise RulesError(f"{where}: 'tokens' is empty")
                entry["tokens"] = list(pat["tokens"])
            elif "regex" in pat:
                try:
                    entry["regex"] = re.compile(pat["regex"], _compile_flags(pat.get("flags")))
                except (re.error, KeyError) as err:
                    raise RulesError(f"{where}: bad regex/flags ({err})")
            else:
                raise RulesError(f"{where}: needs 'tokens' or 'regex'")
            compiled.append(entry)
        patterns[name] = compiled

    return {
        "settings": settings,
        "block_starters": set(raw.get("indent_block_starters", [])),
        "stopwords": set(w.lower() for w in raw.get("english_stopwords", [])),
        "info": info, "keywords": keywords, "patterns": patterns,
    }


_RULES = load_rules()
SETTINGS = _RULES["settings"]
BLOCK_STARTERS = _RULES["block_starters"]
STOPWORDS = _RULES["stopwords"]
LANG_INFO = _RULES["info"]
KEYWORDS = _RULES["keywords"]
PATTERNS = _RULES["patterns"]
LANGUAGES = list(LANG_INFO)                                    # order = order in the JSON file
LANG_COLORS = {lang: LANG_INFO[lang]["color"] for lang in LANGUAGES}
LANG_SHORT = {lang: LANG_INFO[lang]["short"] for lang in LANGUAGES}
SAMPLES = {lang: LANG_INFO[lang]["sample"] for lang in LANGUAGES}

# word -> [(language, points)] so scoring is one dictionary lookup per token
_LOOKUP, _LOOKUP_CI = {}, {}
for _lang in LANGUAGES:
    _table = _LOOKUP_CI if LANG_INFO[_lang]["case_insensitive"] else _LOOKUP
    for _word, _pts in KEYWORDS[_lang].items():
        _table.setdefault(_word.lower() if _table is _LOOKUP_CI else _word, []).append((_lang, _pts))

# extension -> languages
EXTENSIONS = {}
for _lang in LANGUAGES:
    for _ext in LANG_INFO[_lang]["extensions"]:
        EXTENSIONS.setdefault(_ext, []).append(_lang)


# ============================================================
# 2) NOISE REMOVAL (comments + strings)
# ============================================================

_NOISE_PARTS = [
    r'""".*?"""',                          # Python docstring / triple double quotes
    r"'''.*?'''",                          # triple single quotes
    r'`[^`]*`',                            # JavaScript template string / SQL identifier
    r'"(?:\\.|[^"\\\n])*"',
    r"'(?:\\.|[^'\\\n])*'",
    r'/\*.*?\*/',
    r'<!--.*?-->',
    r'//[^\n]*',
    r'^[ \t]*--[^\n]*',                    # SQL comment (only at line start, so  i--  stays safe)
    r'#[^\n]*',                            # #comment  (C directives are rescued below)
]
_FLAGS = re.DOTALL | re.MULTILINE


_C_COMMENTS = (r'/\*.*?\*/', r'//[^\n]*')


def _build_noise(single_quotes, python=False):
    parts = [p for p in _NOISE_PARTS if single_quotes or p != r"'(?:\\.|[^'\\\n])*'"]
    if python:                              # Python: "//" is floor division, "/* */" does not exist
        parts = [p for p in parts if p not in _C_COMMENTS]
    return re.compile("|".join(parts), _FLAGS)


NOISE = _build_noise(True)                 # kept for older code that imports it
_NOISE_NO_SQ = _build_noise(False)         # Rust: 'a is a lifetime, not a string
_NOISE_PY = _build_noise(True, True)

_PY_SIGNS = re.compile(
    r"^[ \t]*(?:def\s+\w+\s*\(.*\)\s*(?:->.*)?:|class\s+\w+[^\n]*:|(?:elif\b[^\n]*|else|try|finally)\s*:|except\b[^\n]*:"
    r"|from\s+[\w.]+\s+import\b|import\s+[\w., ]+$|if\s+__name__\s*==|for\s+\w+(?:\s*,\s*\w+)*\s+in\s+[^\n]*:"
    r"|while\s[^\n]*:|print\s*\()", re.M)
_SEMI_LINE = re.compile(r";[ \t]*(?://[^\n]*)?$", re.M)
_BRACE_LINE = re.compile(r"\{[ \t]*(?://[^\n]*)?$", re.M)
_SLASH_LINE = re.compile(r"^[ \t]*//", re.M)


def looks_python(code):
    """True when the text is clearly Python-shaped (so '//' is floor division, not a comment)."""
    head = code.lstrip()[:20]
    if head.startswith(("<?", "#include", "<!", "<html")):
        return False
    signs = len(_PY_SIGNS.findall(code))
    if not signs or _SLASH_LINE.search(code):
        return False
    return len(_SEMI_LINE.findall(code)) == 0 and len(_BRACE_LINE.findall(code)) <= signs

# a '#' line that is really code: C preprocessor or a Rust attribute
_DIRECTIVE = re.compile(r'#\s*(?:include\s*[<"]|define\s+\w|pragma\s+\w|undef\s+\w|ifn?def\s+\w|endif\b)'
                        r'|#!?\[')
_INLINE_STRING = re.compile(r'"(?:\\.|[^"\\\n])*"')
_INLINE_COMMENT = re.compile(r'//[^\n]*|/\*.*?\*/')


def _scan_noise(code, single_quotes=True, python=None):
    """List of (start, end, kind, keep) - kind is 'string' or 'comment'.
    keep is the text to put back (a C directive / Rust attribute), else None."""
    if python is None:
        python = looks_python(code)
    regex = _NOISE_PY if python else (NOISE if single_quotes else _NOISE_NO_SQ)
    found = []
    for m in regex.finditer(code):
        text = m.group()
        if text[0] == "#":
            line_start = code.rfind("\n", 0, m.start()) + 1
            if (code[line_start:m.start()].strip() == "" or text.startswith("#[")
                    or text.startswith("#![")) and _DIRECTIVE.match(text):
                keep = _INLINE_COMMENT.sub("", _INLINE_STRING.sub('""', text))
                found.append((m.start(), m.end(), "code", keep))
                continue
            found.append((m.start(), m.end(), "comment", None))
        elif text[0] in "\"'`":
            found.append((m.start(), m.end(), "string", None))
        else:
            found.append((m.start(), m.end(), "comment", None))
    return found


def noise_spans(code, single_quotes=True, python=None):
    """(start, end) of every comment/string - the GUI colours these grey."""
    return [(a, b) for a, b, kind, keep in _scan_noise(code, single_quotes, python) if keep is None]


def normalize(code):
    """Windows files use \\r\\n, old Macs \\r. Make everything \\n."""
    return code.replace("\r\n", "\n").replace("\r", "\n")


def remove_noise(code, single_quotes=True, python=None):
    """Returns (clean_code, removed_count, comment_count, string_count).
    Line breaks inside removed text are kept, so line numbers never change."""
    out, last = [], 0
    comments = strings = 0
    for start, end, kind, keep in _scan_noise(code, single_quotes, python):
        out.append(code[last:start])
        text = code[start:end]
        if keep is not None:
            out.append(keep)
        elif kind == "string":
            strings += 1
            out.append(text[0] * 2 + "\n" * text.count("\n"))
        else:
            comments += 1
            out.append(" " + "\n" * text.count("\n"))
        last = end
    out.append(code[last:])
    return "".join(out), comments + strings, comments, strings


# ============================================================
# 3) LEXER
# ============================================================

SYMBOLS = set('{}();,.:#[]"\'')

TOKEN_PATTERN = (
    r'[A-Za-z_][A-Za-z0-9_]*'
    r'|\d+'
    r'|===|!==|==|!=|<=|>=|\+\+|--|::|->|=>|:=|&&|\|\||<<|>>|\+=|-=|\*=|/='
    r'|[+\-*/=<>!&|%?^~@$]'
    r'|[{}();,.:#\[\]"\']'
)

WORD_RE = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
_TOKEN_RE = re.compile(TOKEN_PATTERN)


def lexer(code):
    tokens = []
    for match in _TOKEN_RE.finditer(code):
        text = match.group()
        if WORD_RE.fullmatch(text):
            kind = "WORD"
        elif text.isdigit():
            kind = "NUMBER"
        elif text in SYMBOLS:
            kind = "SYMBOL"
        else:
            kind = "OPERATOR"
        tokens.append((text, kind))
    return tokens


# ============================================================
# 4) SCORING
# ============================================================

def detect_language(tokens):
    """Keyword scoring. Returns (scores, matches)."""
    scores = {lang: 0 for lang in LANGUAGES}
    matches = {lang: {} for lang in LANGUAGES}
    for text, kind in tokens:
        if kind not in ("WORD", "OPERATOR"):
            continue
        hits = _LOOKUP.get(text, ())
        if kind == "WORD":
            hits = list(hits) + _LOOKUP_CI.get(text.lower(), [])
        for lang, pts in hits:
            scores[lang] += pts
            matches[lang][text] = matches[lang].get(text, 0) + 1
    return scores, matches


def keyword_points(lang, word):
    table = KEYWORDS[lang]
    if word in table:
        return table[word]
    if LANG_INFO[lang]["case_insensitive"]:
        for key, pts in table.items():
            if key.lower() == word.lower():
                return pts
    return 0


def check_structure(code, tokens):
    """Brace / semicolon / colon-block structure. Returns (bonus, balanced, rows)."""
    bonus = {lang: 0 for lang in LANGUAGES}
    rows = []
    lines = code.split("\n")
    stripped = [ln.strip() for ln in lines]

    brace_count = sum(1 for t, k in tokens if t in ("{", "}"))
    semicolon_count = sum(1 for t, k in tokens if t == ";")

    # real code blocks: a line ending with {  /  a lone }  /  { ...; ... } on one line
    block_lines = sum(1 for s in stripped
                      if s.endswith("{") or s in ("}", "};", "})", "});")
                      or re.search(r"\{[^{}]*;[^{}]*\}", s))
    semi_lines = sum(1 for s in stripped if s.endswith(";"))
    brace_style = block_lines >= 1 or semi_lines >= 2

    # a colon block starts with a real Python keyword (public:, case:, default: are skipped)
    colon_blocks = 0
    for i in range(len(lines) - 1):
        line = lines[i].rstrip()
        if not line.endswith(":") or not lines[i + 1].startswith((" ", "\t")):
            continue
        first = re.match(r"\s*([A-Za-z_]+)", line)
        if first and first.group(1) in BLOCK_STARTERS and "{" not in line and ";" not in line:
            colon_blocks += 1

    brace_langs = [l for l in LANGUAGES if LANG_INFO[l]["uses_braces"]]
    indent_langs = [l for l in LANGUAGES if LANG_INFO[l]["uses_indent"]]

    if brace_style:
        for lang in brace_langs:
            bonus[lang] += 2
        rows.append(("Braces / semicolons",
                     f"{block_lines} block line(s), {semi_lines} ';' line(s)",
                     "brace languages  +2 each"))
    else:
        rows.append(("Braces / semicolons", "none found", "no points"))

    capped = min(colon_blocks, 4)
    if colon_blocks:
        for lang in indent_langs:
            bonus[lang] += capped * 3
    elif not brace_style:
        for lang in indent_langs:
            bonus[lang] += 2
    rows.append(("Colon + indented line", f"{colon_blocks} block(s)",
                 f"indent languages  +{capped * 3}" if colon_blocks else
                 ("indent languages  +2 (no braces at all)" if not brace_style else "no points")))

    open_count = sum(1 for t, k in tokens if t == "{")
    close_count = sum(1 for t, k in tokens if t == "}")
    balanced = (open_count == close_count)
    rows.append(("Braces balanced", f"{{ = {open_count},  }} = {close_count}",
                 "OK" if balanced else "NOT balanced (code may be broken)"))
    return bonus, balanced, rows


def _pattern_count(entry, clean, positions, words):
    """How many times one pattern matches (never more than entry['max'])."""
    limit = entry["max"]
    count = 0
    if "regex" in entry:
        for _ in entry["regex"].finditer(clean):
            count += 1
            if count >= limit:
                break
        return count
    seq = entry["tokens"]
    n = len(seq)
    starts = range(len(words)) if seq[0] == "?" else positions.get(seq[0], ())
    for i in starts:
        if i + n > len(words):
            continue
        if all(seq[j] == "?" or seq[j] == words[i + j] for j in range(n)):
            count += 1
            if count >= limit:
                break
    return count


def check_patterns(clean, tokens):
    """Special patterns from languages.json. Returns (bonus, hits)."""
    bonus = {lang: 0 for lang in LANGUAGES}
    hits = []
    words = [t for t, k in tokens]
    positions = {}
    for i, w in enumerate(words):
        positions.setdefault(w, []).append(i)
    for lang in LANGUAGES:
        for entry in PATTERNS[lang]:
            count = _pattern_count(entry, clean, positions, words)
            if count:
                pts = entry["points"] * count
                bonus[lang] += pts
                label = entry["desc"] + (f"  x{count}" if count > 1 else "")
                hits.append((label, lang, pts))
    return bonus, hits


# ============================================================
# 5) "IS THIS EVEN CODE?" - English text detection
# ============================================================

_CODE_SYMBOLS = set("{}();[]=<>+*/&|%") | {"::", "->", "=>", ":=", "==", "!=", "<=", ">=", "&&", "||", "+=", "-="}


def looks_like_prose(tokens):
    """True for plain English: many common English words, almost no code symbols."""
    words = [t for t, k in tokens if k == "WORD"]
    if len(words) < SETTINGS["prose_min_words"]:
        return False
    common = sum(1 for w in words if w.lower() in STOPWORDS)
    symbols = sum(1 for t, k in tokens if t in _CODE_SYMBOLS)
    return (common / len(words) >= SETTINGS["prose_stopword_ratio"]
            and symbols / len(words) <= SETTINGS["prose_symbol_ratio"])


# ============================================================
# 6) SYNTAX CHECKS (brackets, quotes, Python indentation)
# ============================================================

_OPEN, _CLOSE = "([{", ")]}"
_PAIR = {")": "(", "]": "[", "}": "{"}


def check_brackets(clean):
    """Match ( [ { with ) ] }. Reports the line of the bracket that is really missing."""
    issues = []
    stack = []                                   # (char, line)
    line = 1
    for ch in clean:
        if ch == "\n":
            line += 1
        elif ch in _OPEN:
            stack.append((ch, line))
        elif ch in _CLOSE:
            if stack and stack[-1][0] == _PAIR[ch]:
                stack.pop()
                continue
            deeper = next((i for i in range(len(stack) - 1, -1, -1) if stack[i][0] == _PAIR[ch]), None)
            if deeper is not None:               # openers above the match were never closed
                for o, ol in stack[deeper + 1:]:
                    issues.append({"line": ol, "kind": "bracket", "message": f"'{o}' is never closed"})
                del stack[deeper:]
            elif stack:                          # nothing matches: wrong closing character
                o, ol = stack.pop()
                issues.append({"line": line, "kind": "bracket",
                               "message": f"'{ch}' closes '{o}' from line {ol} (wrong bracket type)"})
            else:
                issues.append({"line": line, "kind": "bracket",
                               "message": f"Unmatched '{ch}' (nothing was opened)"})
    for ch, ln in stack:
        issues.append({"line": ln, "kind": "bracket", "message": f"'{ch}' is never closed"})
    return issues


def check_quotes(clean, single_quotes):
    """Complete strings were already turned into "" - an odd number of quotes left = unfinished string."""
    issues = []
    for n, text in enumerate(clean.split("\n"), 1):
        if text.count('"') % 2:
            issues.append({"line": n, "kind": "quote", "message": 'Unterminated string (odd number of ")'})
        elif single_quotes and text.count("'") % 2:
            issues.append({"line": n, "kind": "quote", "message": "Unterminated string (odd number of ')"})
    return issues


def check_python_indent(clean):
    issues = []
    lines = clean.split("\n")
    stack = [0]                      # indentation levels that are open
    depth = 0                        # (, [, { currently open -> continuation lines
    expect_block = None              # line number of a header that needs an indented body
    continued = False                # previous line ended with a backslash
    uses_tab = uses_space = False
    for n, raw in enumerate(lines, 1):
        text = raw.rstrip()
        body = text.strip()
        in_continuation = depth > 0 or continued
        if body:
            lead = raw[:len(raw) - len(raw.lstrip())]
            if "\t" in lead and " " in lead:
                issues.append({"line": n, "kind": "indent", "message": "Tabs and spaces are mixed in the indentation"})
            uses_tab |= "\t" in lead
            uses_space |= " " in lead
            if not in_continuation:
                width = len(lead.replace("\t", "    "))
                if expect_block is not None:
                    if width <= stack[-1]:
                        issues.append({"line": expect_block, "kind": "indent",
                                       "message": "Expected an indented block after this line"})
                    else:
                        stack.append(width)
                    expect_block = None
                elif width > stack[-1]:
                    issues.append({"line": n, "kind": "indent", "message": "Unexpected indent"})
                    stack.append(width)
                else:
                    while width < stack[-1]:
                        stack.pop()
                    if width != stack[-1]:
                        issues.append({"line": n, "kind": "indent",
                                       "message": "Unindent does not match any outer indentation level"})
                        stack.append(width)
                first = re.match(r"([A-Za-z_]+)", body)
                if body.endswith(":") and first and first.group(1) in BLOCK_STARTERS:
                    expect_block = n
        for ch in body:
            if ch in _OPEN:
                depth += 1
            elif ch in _CLOSE:
                depth = max(0, depth - 1)
        continued = body.endswith("\\")
    if expect_block is not None:
        issues.append({"line": expect_block, "kind": "indent", "message": "Expected an indented block after this line"})
    if uses_tab and uses_space:
        issues.append({"line": 1, "kind": "indent", "message": "File uses both tabs and spaces for indentation"})
    return issues


def check_python_real(code):
    """Ask Python's own parser. Returns (ok, issues)."""
    try:
        with _warnings.catch_warnings():
            _warnings.simplefilter("ignore")
            ast.parse(code)
        return True, []
    except SyntaxError as err:
        msg = (err.msg or "invalid syntax").strip()
        return False, [{"line": max(1, err.lineno or 1), "kind": "syntax", "message": f"Python says: {msg}"}]
    except (ValueError, RecursionError, MemoryError):
        return None, []                                    # could not check (null bytes, absurd nesting)


def check_json_real(code):
    try:
        json.loads(code)
        return True, []
    except ValueError as err:
        return False, [{"line": max(1, getattr(err, "lineno", 1)), "kind": "syntax",
                        "message": f"JSON says: {getattr(err, 'msg', str(err))}"}]
    except RecursionError:
        return None, []


def check_syntax(clean, winner, code=None):
    """Best-effort syntax problems for the detected language. [] when there is no winner.
    Python and JSON are checked with the real parsers (when `code` is given)."""
    if not winner:
        return []
    info = LANG_INFO[winner]
    real_ok, real = None, []
    if code is not None and winner == "Python":
        real_ok, real = check_python_real(code)
    elif code is not None and winner == "JSON":
        real_ok, real = check_json_real(code)
    if real_ok:
        return []                                          # the real parser says: valid
    issues = list(real)
    taken = {i["line"] for i in real}
    extra = check_brackets(clean)
    extra += check_quotes(clean, info["single_quote_strings"] and winner != "HTML")
    if winner == "Python":
        extra += check_python_indent(clean)
    issues += [i for i in extra if i["line"] not in taken] if real else extra
    seen, unique = set(), []
    for issue in sorted(issues, key=lambda i: (i["line"], i["message"])):
        key = (issue["line"], issue["message"])
        if key not in seen:
            seen.add(key)
            unique.append(issue)
    return unique[:100]


# ============================================================
# 7) CODE STATS
# ============================================================

def code_stats(code, clean, tokens, comments, strings):
    orig_lines = code.split("\n")
    clean_lines = clean.split("\n")
    if code.endswith("\n"):                      # the empty "line" after the last newline is not a line
        orig_lines, clean_lines = orig_lines[:-1], clean_lines[:-1]
    total = len(orig_lines)
    blank = sum(1 for o in orig_lines if not o.strip())
    comment_lines = sum(1 for o, c in zip(orig_lines, clean_lines) if o.strip() and not c.strip())
    code_lines = total - blank - comment_lines
    non_blank = total - blank
    lengths = [len(o) for o in orig_lines] or [0]
    indents = [len(o) - len(o.lstrip()) for o in orig_lines if o.strip()] or [0]
    identifiers = {t for t, k in tokens if k == "WORD"}
    return {
        "Total lines": total,
        "Code lines": code_lines,
        "Comment lines": comment_lines,
        "Blank lines": blank,
        "Comment ratio": f"{(comment_lines / non_blank * 100) if non_blank else 0:.1f}%",
        "Characters": len(code),
        "Tokens": len(tokens),
        "Unique words": len(identifiers),
        "Comments": comments,
        "Strings": strings,
        "Longest line": max(lengths),
        "Average line length": f"{sum(lengths) / len(lengths):.1f}",
        "Deepest indent": max(indents),
    }


# ============================================================
# 8) THE MAIN FUNCTION
# ============================================================

def _extension_hint(filename):
    if not filename:
        return []
    return EXTENSIONS.get(Path(str(filename)).suffix.lower(), [])


def _shebang_hint(code):
    first = code.split("\n", 1)[0]
    if not first.startswith("#!"):
        return None
    for lang in LANGUAGES:
        if any(s in first.lower() for s in LANG_INFO[lang]["shebang"]):
            return lang
    return None


def _confidence(best_score, margin):
    s = SETTINGS
    if margin < s["low_margin"] or best_score < s["low_score"]:
        return "Low"
    if margin < s["medium_margin"] or best_score < s["high_score"]:
        return "Medium"
    return "High"


def _ranking(scores, total):
    order = sorted(LANGUAGES, key=lambda l: -scores[l])       # stable: ties keep JSON order
    return [{"lang": l, "score": scores[l],
             "share": (scores[l] / total * 100) if total else 0.0} for l in order]


def _json_valid(code):
    text = code.strip()
    if not text or text[0] not in "{[":
        return False
    try:
        return isinstance(json.loads(text), (dict, list)) and len(text) > 1
    except (ValueError, RecursionError):
        return False


def _is_binary(code):
    if not code:
        return False
    bad = sum(1 for ch in code[:20000] if ch < " " and ch not in "\t\n\r\f")
    return bad / min(len(code), 20000) > 0.02


def _run(code, filename, single_quotes):
    s = SETTINGS
    clean, removed, comments, strings = remove_noise(code, single_quotes)
    tokens = lexer(clean)
    kinds = {"WORD": 0, "NUMBER": 0, "SYMBOL": 0, "OPERATOR": 0}
    for t, k in tokens:
        kinds[k] += 1
    stats = code_stats(code, clean, tokens, comments, strings)
    warnings = []

    scores, matches = detect_language(tokens)
    keyword_total = sum(scores.values())
    bonus_struct, balanced, struct_rows = check_structure(clean, tokens)
    bonus_pat, hits = check_patterns(clean, tokens)
    if "JSON" in bonus_pat and _json_valid(code):             # parsed OK = certain
        bonus_pat["JSON"] += 15
        hits.append(("Valid JSON (parsed without errors)", "JSON", 15))
    evidence = keyword_total + sum(bonus_pat.values())

    ext_langs = _extension_hint(filename)
    shebang_lang = _shebang_hint(code)

    prose = looks_like_prose(tokens)
    result_override = None
    if not code.strip():
        result_override = "Unknown"
        warnings.append("Nothing to analyse - the input is empty. Paste some code or open a file.")
    elif _is_binary(code):
        result_override = "Not code"
        warnings.append("This looks like binary data (not text), so it cannot be a source file.")
    elif prose and (evidence < s["high_score"] or sum(1 for t, k in tokens if k == "WORD") >= 12):
        result_override = "Not code"             # (a short snippet that already shows real code evidence is not prose)
    elif evidence == 0:
        result_override = "Unknown"

    if result_override:
        scores = {lang: 0 for lang in LANGUAGES}
        matches = {lang: {} for lang in LANGUAGES}
        hits = []
    else:
        for lang in LANGUAGES:
            scores[lang] += bonus_struct[lang] + bonus_pat[lang]
        if ext_langs:
            pts = s["extension_bonus"] if len(ext_langs) == 1 else s["extension_bonus_shared"]
            for lang in ext_langs:
                scores[lang] += pts
        if shebang_lang:
            scores[shebang_lang] += s["shebang_bonus"]

    total = sum(scores.values())
    ranking = _ranking(scores, total)
    best, second = ranking[0]["lang"], ranking[1]["lang"] if len(ranking) > 1 else ranking[0]["lang"]
    best_score = scores[best]
    second_score = scores[second] if second != best else 0
    margin = ((best_score - second_score) / best_score * 100) if best_score else 0.0

    winner, percent = None, 0
    confidence = "None"
    if result_override:
        result = result_override
    elif best_score < s["min_score"]:
        result = "Unknown"                                 # evidence too thin for any language
        warnings.append("Doesn't match any supported language "
                        f"(best score {best_score} is below the minimum of {s['min_score']}).")
    else:
        result = best
        winner = best
        percent = best_score / total * 100
        confidence = _confidence(best_score, margin)
        if best_score == second_score:                      # exact tie: answer the first of them, but say so
            confidence = "Low"
            warnings.append(f"{best} and {second} look identical in this snippet - guessing {best}. "
                            "Add a few more lines (an import, a main function...) to be sure.")
        if margin < s["low_margin"]:
            warnings.append(f"Low confidence: {best} and {second} are close "
                            f"(margin {margin:.0f}%, limit {s['low_margin']}%).")
        if best_score < s["low_score"]:
            warnings.append(f"Very little evidence ({best_score} points). Paste more code for a reliable answer.")
        if len(ext_langs) >= 1 and winner not in ext_langs:
            warnings.append(f"The file extension suggests {' / '.join(ext_langs)}, "
                            f"but the code looks like {winner}.")

    if result == "Not code":
        warnings.append("This looks like plain text, not source code.")
    elif result == "Unknown" and not warnings:
        warnings.append("Doesn't match any supported language (no keywords or patterns found).")
    elif result == "Not sure":
        warnings.append(f"Tie between {best} and {second} - not enough evidence to choose.")

    alternatives = []
    if winner:
        floor = best_score * (1 - s["low_margin"] / 100)
        alternatives = [r["lang"] for r in ranking[1:4] if r["score"] >= floor and r["score"] >= s["min_score"]]
        if alternatives and best_score != second_score:
            warnings.append("Also possible: " + ", ".join(alternatives) + ".")

    syntax_issues = check_syntax(clean, winner, code)
    if syntax_issues:
        warnings.append(f"{len(syntax_issues)} possible syntax problem(s) found - see the Syntax tab.")

    return {
        "clean": clean, "removed": removed, "comments": comments, "strings": strings,
        "tokens": tokens, "kinds": kinds,
        "scores": scores, "total": total, "matches": matches,
        "struct_rows": struct_rows, "hits": hits, "balanced": balanced,
        "result": result, "percent": percent, "tie": (best, second),
        "winner": winner,
        "lines": len(code.split("\n")), "keyword_total": keyword_total,
        "braces": sum(1 for t, k in tokens if t in ("{", "}")),
        "ranking": ranking, "margin": margin, "confidence": confidence, "alternatives": alternatives,
        "empty": not code.strip(), "python_mode": looks_python(code),
        "warnings": warnings, "stats": stats, "syntax_issues": syntax_issues,
        "extension_hint": ext_langs, "shebang_hint": shebang_lang,
        "source": str(filename) if filename else None,
        "truncated": False, "engine_version": ENGINE_VERSION,
    }


def analyze(code, filename=None):
    """Detect the language of `code`. `filename` (optional) adds a file-extension hint."""
    if code is None:
        code = ""
    elif isinstance(code, (bytes, bytearray)):
        code = decode_bytes(code)
    code = normalize(str(code).lstrip("\ufeff"))
    truncated = len(code) > SETTINGS["max_chars"]
    if truncated:
        code = code[:SETTINGS["max_chars"]]
    data = _run(code, filename, True)
    winner = data["winner"]
    if winner and not LANG_INFO[winner]["single_quote_strings"]:
        data = _run(code, filename, False)         # e.g. Rust: re-clean without 'single quote' strings
    if truncated:
        data["truncated"] = True
        data["warnings"].append(f"Input was longer than {SETTINGS['max_chars']:,} characters - only the start was analysed.")
    return data


def decode_bytes(raw):
    """Bytes -> text for any common encoding (UTF-8, UTF-8 with BOM, UTF-16, Windows-1252)."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16")
        except UnicodeError:
            pass
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def read_text_file(path):
    """Read a code file on any OS: any line ending, any common encoding, never crashes on bad bytes."""
    with open(path, "rb") as f:
        return normalize(decode_bytes(f.read()))
