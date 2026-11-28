import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import analyze, decode_bytes, read_text_file, LANGUAGES


class ThingsASirMightTry(unittest.TestCase):
    def test_empty_and_blank_input(self):
        for text in ("", "   ", "\n\n\t\n"):
            d = analyze(text)
            self.assertEqual(d["result"], "Unknown")
            self.assertTrue(d["empty"])
            self.assertTrue(any("empty" in w for w in d["warnings"]))

    def test_none_and_bytes_do_not_crash(self):
        self.assertEqual(analyze(None)["result"], "Unknown")
        self.assertEqual(analyze(b"def f():\n    return 1\n")["winner"], "Python")

    def test_binary_is_not_code(self):
        d = analyze("\x00\x01\x02\x03\x04abc\x00\x00\x05\x06")
        self.assertEqual(d["result"], "Not code")

    def test_python_floor_division_is_not_a_comment(self):
        d = analyze("x = 7 // 2\nfor i in range(3):\n    print(i // 2)\n")
        self.assertEqual(d["winner"], "Python")
        self.assertIn("range", d["clean"])
        self.assertEqual(d["comments"], 0)

    def test_c_comments_still_work_next_to_python_looking_text(self):
        d = analyze("int main() {\n  // print(x)\n  return 0; // done\n}\n")
        self.assertEqual(d["winner"], "C")
        self.assertEqual(d["comments"], 2)

    def test_function_without_semicolon_is_javascript(self):
        self.assertEqual(analyze("function add(a,b){ return a+b }")["winner"], "JavaScript")

    def test_printf_alone_is_c(self):
        self.assertEqual(analyze('printf("hi");')["winner"], "C")

    def test_ties_give_an_answer_with_low_confidence(self):
        d = analyze("int add(int a, int b) { return a + b; }")
        self.assertIsNotNone(d["winner"])
        self.assertEqual(d["confidence"], "Low")
        self.assertTrue(d["alternatives"])

    def test_ruby_is_not_called_plain_text(self):
        self.assertEqual(analyze("def hello\n  puts 'hi'\nend\n")["winner"], "Ruby")

    def test_swift_is_not_go_and_bash_is_not_php(self):
        self.assertEqual(analyze("func f() -> Int { return 1 }\nlet x = 5\nif let y = Optional(x) { print(y) }")["winner"], "Swift")
        self.assertEqual(analyze("#!/bin/bash\necho hi\nfor i in 1 2 3; do echo $i; done")["winner"], "Bash")

    def test_all_languages_have_a_sample_that_detects(self):
        from engine import SAMPLES
        self.assertGreaterEqual(len(LANGUAGES), 18)
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                self.assertEqual(analyze(SAMPLES[lang])["winner"], lang)


class RealParsers(unittest.TestCase):
    def test_python_real_syntax_error_line(self):
        d = analyze("def f(:\n    return 1\nprint(f())\n")
        self.assertEqual(d["winner"], "Python")
        self.assertTrue(any(i["message"].startswith("Python says") for i in d["syntax_issues"]))

    def test_valid_python_has_no_issues(self):
        self.assertEqual(analyze("def f(x):\n    return x // 2\n")["syntax_issues"], [])

    def test_json_trailing_comma(self):
        d = analyze('{"a": 1, "b": 2,}')
        self.assertEqual(d["winner"], "JSON")
        self.assertTrue(any("JSON says" in i["message"] for i in d["syntax_issues"]))

    def test_valid_json(self):
        d = analyze('{"a": [1, 2, 3], "b": null}')
        self.assertEqual(d["winner"], "JSON")
        self.assertEqual(d["syntax_issues"], [])


class Files(unittest.TestCase):
    def test_utf16_and_bom_files(self):
        self.assertEqual(decode_bytes("x = 1\n".encode("utf-16")), "x = 1\n")
        self.assertEqual(decode_bytes(b"\xef\xbb\xbfx = 1"), "x = 1")
        self.assertIn("caf", decode_bytes(b"caf\xe9"))          # Windows-1252, no crash

    def test_read_file_with_bad_bytes(self):
        import tempfile
        with tempfile.NamedTemporaryFile("wb", suffix=".py", delete=False) as f:
            f.write(b"print('a\xff\xfeb')\r\nx = 1\r\n")
        try:
            text = read_text_file(f.name)
            self.assertNotIn("\r", text)
            self.assertEqual(analyze(text, "a.py")["winner"], "Python")
        finally:
            os.remove(f.name)


class Speed(unittest.TestCase):
    def test_worst_case_inputs_finish_fast(self):
        import time
        nasty = ["a" * 250000, "{" * 100000, "'" * 100000, "x = 1 + " * 30000, "<" * 100000,
                 "(" * 100000, "a: " * 80000, "\n" * 200000, "if " * 80000 + ":", "#" * 200000]
        for text in nasty:
            t = time.time()
            analyze(text)
            self.assertLess(time.time() - t, 8.0, text[:10])


if __name__ == "__main__":
    unittest.main()
