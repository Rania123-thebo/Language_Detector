import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import engine
from engine import analyze, SAMPLES, LANGUAGES


class FixesFromTheTodoList(unittest.TestCase):
    def test_python_docstring_keywords_are_ignored(self):
        code = '"""\nint char void printf scanf malloc\n"""\ndef f():\n    pass\n'
        d = analyze(code)
        self.assertEqual(d["result"], "Python")
        self.assertEqual(d["scores"]["C"], 0)           # docstring words must not leak into C

    def test_triple_single_quotes_and_line_numbers_kept(self):
        clean = analyze("x = 1\n'''a\nb'''\ny = 2\n")["clean"]
        self.assertEqual(clean.count("\n"), 4)          # same number of lines as the input

    def test_colon_labels_do_not_give_python_points(self):
        code = "class A {\npublic:\n    int x;\n};\nint main() {\n    switch (1) {\n    case 1:\n        break;\n    default:\n        break;\n    }\n}\n"
        d = analyze(code)
        self.assertEqual(d["result"], "C++")
        self.assertIn("0 block", [r[1] for r in d["struct_rows"] if r[0] == "Colon + indented line"][0])
        self.assertLess(d["scores"]["Python"], d["scores"]["C++"])      # only the word 'class' scores

    def test_real_python_colon_blocks_still_count(self):
        d = analyze("def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n")
        self.assertEqual(d["result"], "Python")

    def test_plain_english_is_not_code(self):
        d = analyze("The quick brown fox is in the house and not here")
        self.assertEqual(d["result"], "Not code")
        self.assertIsNone(d["winner"])

    def test_short_python_with_in_and_not_is_not_english(self):
        self.assertEqual(analyze("if x in y and z is not None:\n    pass\n")["result"], "Python")

    def test_unknown_below_threshold(self):
        d = analyze("int x;")
        self.assertIn(d["result"], ("Unknown", "Not sure"))
        d = analyze("hello_world_variable = something_else")
        self.assertEqual(analyze("")["result"], "Unknown")
        self.assertEqual(analyze("   \n\n")["result"], "Unknown")

    def test_unknown_message(self):
        d = analyze("zzz yyy xxx")
        self.assertEqual(d["result"], "Unknown")
        self.assertTrue(any("Doesn't match any supported language" in w for w in d["warnings"]))

    def test_low_confidence_warning_when_margin_small(self):
        # equal-looking evidence for C and C++ -> small margin must warn
        d = analyze("#include <stdio.h>\nint main() { cout << 1; return 0; }\n")
        if d["winner"]:
            if d["margin"] < 20:
                self.assertEqual(d["confidence"], "Low")
                self.assertTrue(any("Low confidence" in w for w in d["warnings"]))
        else:
            self.assertEqual(d["result"], "Not sure")

    def test_low_confidence_for_tiny_evidence(self):
        d = analyze("print('hello')")
        self.assertEqual(d["winner"], "Python")
        self.assertEqual(d["confidence"], "Low")
        self.assertTrue(any("Very little evidence" in w for w in d["warnings"]))

    def test_strong_result_is_high_confidence_no_warning(self):
        d = analyze(SAMPLES["Java"])
        self.assertEqual(d["confidence"], "High")
        self.assertEqual(d["warnings"], [])

    def test_top3_ranking(self):
        d = analyze(SAMPLES["Go"])
        self.assertEqual(len(d["ranking"]), len(LANGUAGES))
        self.assertEqual(d["ranking"][0]["lang"], "Go")
        scores = [r["score"] for r in d["ranking"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_extension_hint(self):
        base = analyze("x = 1\n")
        hinted = analyze("x = 1\n", "a.py")
        self.assertGreater(hinted["scores"]["Python"], base["scores"]["Python"])
        mismatch = analyze(SAMPLES["Go"], "wrong.py")
        self.assertEqual(mismatch["winner"], "Go")
        self.assertTrue(any("extension" in w for w in mismatch["warnings"]))

    def test_extension_alone_does_not_invent_a_language(self):
        self.assertEqual(analyze("zzz yyy xxx", "a.py")["result"], "Unknown")


class NewLanguages(unittest.TestCase):
    def test_every_sample_detects_as_itself(self):
        for lang, code in SAMPLES.items():
            with self.subTest(lang=lang):
                self.assertEqual(analyze(code)["winner"], lang)

    def test_previous_worst_cases(self):
        cases = {
            "Go": 'package main\nimport "fmt"\nfunc main() {\n fmt.Println("hi")\n}',
            "Rust": 'fn main() {\n let x: i32 = 5;\n println!("{}", x);\n}',
            "C#": 'using System;\nclass P { static void Main() { Console.WriteLine("hi"); } }',
            "PHP": "<?php\n$x = 5;\necho $x;\n?>",
            "SQL": "select * from users where id = 1;",
            "HTML": "<html><body><h1>Hi</h1></body></html>",
            "JavaScript": "const x = 5;\nfunction add(a,b){ return a+b; }\nconsole.log(add(x,2));",
        }
        for lang, code in cases.items():
            with self.subTest(lang=lang):
                self.assertEqual(analyze(code)["winner"], lang)


class SyntaxChecks(unittest.TestCase):
    def messages(self, code):
        return [i["message"] for i in analyze(code)["syntax_issues"]]

    def test_unclosed_bracket_reports_line(self):
        d = analyze("#include <stdio.h>\nint main() {\n    printf(\"hi\";\n    return 0;\n}\n")
        self.assertTrue(any(i["line"] == 3 for i in d["syntax_issues"]))

    def test_wrong_bracket_type(self):
        self.assertTrue(any("wrong bracket" in m for m in self.messages(
            'public class A {\n  public static void main(String[] args) {\n    int[] a = new int[3);\n    System.out.println("x");\n  }\n}\n')))

    def test_unterminated_string(self):
        self.assertTrue(any("nterminated" in m for m in self.messages(
            'def f():\n    x = "abc\n    return 1\n')))

    def test_python_mixed_tabs_spaces(self):
        d = analyze("def f():\n    x = 1\n\ty = 2\n    return x\n")
        self.assertTrue(any("tabs" in i["message"].lower() for i in d["syntax_issues"]))

    def test_python_missing_indent(self):
        self.assertTrue(any("Expected an indented block" in m for m in self.messages(
            "def f():\nreturn 1\nprint(f())\n")))

    def test_clean_code_has_no_issues(self):
        for lang, code in SAMPLES.items():
            with self.subTest(lang=lang):
                self.assertEqual(analyze(code)["syntax_issues"], [])

    def test_rust_lifetimes_do_not_break_bracket_check(self):
        code = "fn longest<'a>(x: &'a str, y: &'a str) -> &'a str {\n    if x.len() > y.len() { x } else { y }\n}\n"
        d = analyze(code)
        self.assertEqual(d["winner"], "Rust")
        self.assertEqual(d["syntax_issues"], [])

    def test_no_syntax_check_without_winner(self):
        self.assertEqual(analyze("zzz yyy")["syntax_issues"], [])


class StatsAndNoise(unittest.TestCase):
    def test_stats(self):
        code = "# a comment\n\nx = 1\ny = 2\n"
        s = analyze(code)["stats"]
        self.assertEqual(s["Total lines"], 4)
        self.assertEqual(s["Blank lines"], 1)
        self.assertEqual(s["Comment lines"], 1)
        self.assertEqual(s["Code lines"], 2)

    def test_c_directives_survive_but_python_comments_do_not(self):
        self.assertIn("#include", analyze("#include <stdio.h>\nint main(){}\n")["clean"])
        self.assertNotIn("include", analyze("# include this later\nx = 1\n")["clean"])

    def test_strings_and_comments_are_removed(self):
        d = analyze('x = "printf scanf" # malloc\n')
        self.assertEqual(d["scores"]["C"], 0)

    def test_crlf(self):
        self.assertEqual(analyze("def f():\r\n    pass\r\n")["winner"], "Python")

    def test_huge_input_is_truncated_not_crashed(self):
        old = engine.SETTINGS["max_chars"]
        engine.SETTINGS["max_chars"] = 1000
        try:
            d = analyze("x = 1\n" * 500)
        finally:
            engine.SETTINGS["max_chars"] = old
        self.assertTrue(d["truncated"])


class RulesFile(unittest.TestCase):
    @staticmethod
    def rules():
        with open(engine.RULES_FILE, encoding="utf-8") as f:
            return json.load(f)

    def write(self, obj):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj))
        self.addCleanup(os.remove, path)
        return path

    def test_bad_json(self):
        with self.assertRaises(engine.RulesError):
            engine.load_rules(self.write("{not json"))

    def test_missing_file(self):
        with self.assertRaises(engine.RulesError):
            engine.load_rules("/nonexistent/rules.json")

    def test_bad_regex_names_the_language(self):
        rules = self.rules()
        rules["languages"]["C"]["patterns"].append({"desc": "x", "regex": "(", "points": 1})
        with self.assertRaises(engine.RulesError) as cm:
            engine.load_rules(self.write(rules))
        self.assertIn("'C'", str(cm.exception))

    def test_new_language_needs_only_json(self):
        rules = self.rules()
        rules["languages"]["Lua"] = {"color": "#000080", "short": "Lua", "extensions": [".lua"],
                                     "keywords": {"local": 4, "end": 1}, "patterns": [], "sample": ""}
        loaded = engine.load_rules(self.write(rules))
        self.assertIn("Lua", loaded["info"])


if __name__ == "__main__":
    unittest.main()
