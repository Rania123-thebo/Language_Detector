# LangX - Programming Language Detector (v3, website edition)

Paste code or drop a file and LangX tells you **which language it is, how sure it is, and why**.
Detects **18 languages**: C, C++, Java, Python, JavaScript, TypeScript, C#, Go, Rust, PHP, Ruby, Kotlin, Swift, SQL, HTML, CSS, JSON, Bash.
Works on Windows, macOS and Linux. Needs only **Python 3.8+**. Nothing to install, no internet, no tkinter.


**🌐 Live Demo:** [https://myclinicproject.infinityfree.io/?i=1]

## Run it (website, recommended)
- Windows: double-click `run.bat`, or in a terminal: `python app.py`
- macOS / Linux: `./run.sh`, or `python3 app.py`

Your browser opens at `http://127.0.0.1:8765/`. Press Ctrl+C in the terminal to stop.
If the port is busy it picks the next free one and prints the address. The server only listens on your own computer.

## What the website has
- **Detect**: live detection while you type, line numbers with problem lines marked, open a file or drop it on the editor, Ctrl+Enter, a sample for every language.
- **Result**: language, confidence (High / Medium / Low), share, ranking bars, and tabs: Problems, Why this answer, Tokens, Cleaned code. Copy the report or download it as `.txt` / `.json`.
- **Compiler pipeline tree**: an animated diagram of Source, Noise remover, Lexer, Parser, Scoring and the candidate languages. It rebuilds on every change, has Play / Step controls and a written trace.
- **Many files**: open a batch, compare the language with the extension, download a CSV.
- **Accuracy**: runs the dataset test, with a per-language table and confusion matrix.
- **Languages**: the supported list. Light and dark themes (remembered, follows your system by default).

## Other ways to run
- Terminal: `python main.py samples/test.cpp`, `python main.py a.py --json`, `python main.py --history`, `python main.py --evaluate`, `python main.py --web`
- Old desktop window: `python gui.py` (needs tkinter; if it is missing, the website opens instead)

## What changed in v3 (fixes)
- Short snippets that used to give *Unknown* now work: `function add(a,b){...}`, `printf("hi");`.
- Ties no longer end in "Not sure": LangX picks the most likely language, marks it **Low confidence** and lists the other possibilities.
- Python `//` (floor division) is no longer treated as a comment.
- Ruby was called "plain text", Swift was called Go, Bash was called PHP. Those languages are now supported.
- Python is checked with Python's own parser and JSON with the JSON parser, so error messages and line numbers are exact.
- Empty input, binary data, `None`, UTF-16 / BOM / Windows-1252 files, huge input (capped at 300,000 characters) and very long lines are handled without crashing or freezing.
- The old design needed tkinter, which is missing on many computers. The website version needs nothing.

## Rules live in `languages.json`
To add a language, add one block there (colour, extensions, keywords with points, optional patterns, a sample). No Python change is needed.
Pattern types: `tokens` (a token sequence, `?` = any one token) or `regex` (searched after comments and strings are removed; flags `i`, `m`, `s`; `max` = hits counted). Thresholds are in the `settings` block.

## Files
- `app.py` website server (standard library only) and `web/` (index.html, style.css, app.js)
- `engine.py` detection logic, `languages.json` all rules
- `main.py` terminal version, `gui.py` old desktop window, `evaluate.py` accuracy report
- `storage.py`, `report.py` history/settings and reports for the terminal version
- `dataset/` labelled test files (one folder per language), `samples/` small examples
- `tests/` run: `python -m unittest discover -s tests -t .`

## Accuracy (honest numbers)
On the 130 files in `dataset/` (content only, no extension hint): **98.5 % correct (128/130), 99.2 % top-2**.
The two misses are very short, genuinely ambiguous snippets, and both were answered with *Low* confidence.
A second set of 64 realistic snippets (`tests/test_realworld.py`) is also all correct.
This is still a small, self-made test written by the author of the rules. Real accuracy on other people's code is unknown, so add your own files to `dataset/<Language>/` and press "Run the accuracy test".

## Known limitations
- One or two lines can be valid in several languages (C / C++ / Java / C#). LangX gives its best guess with Low confidence.
- A file that mixes languages (HTML with JavaScript inside) gets one answer.
- Languages outside the list are reported as Unknown, or as the nearest language with low confidence.
- Only Python and JSON get a real syntax check. For other languages the check is best-effort (brackets and strings).
