import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import analyze, SAMPLES
from storage import Storage, HISTORY_LIMIT, RECENT_LIMIT
import report
import evaluate


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.st = Storage(Path(self.tmp.name) / "home")

    def test_defaults_when_nothing_saved(self):
        s = self.st.load_settings()
        self.assertEqual(s["theme"], "dark")
        self.assertTrue(s["motion"])

    def test_settings_roundtrip(self):
        self.st.save_settings(theme="light", motion=False)
        s = Storage(self.st.home).load_settings()
        self.assertEqual((s["theme"], s["motion"]), ("light", False))

    def test_corrupt_settings_fall_back_to_defaults(self):
        self.st.home.mkdir(parents=True)
        self.st.settings_path.write_text("{broken", encoding="utf-8")
        self.assertEqual(self.st.load_settings()["theme"], "dark")
        self.assertTrue(self.st.last_error)

    def test_wrong_types_are_ignored(self):
        self.st.home.mkdir(parents=True)
        self.st.settings_path.write_text(json.dumps({"theme": "neon", "motion": "yes"}), encoding="utf-8")
        s = self.st.load_settings()
        self.assertEqual((s["theme"], s["motion"]), ("dark", True))

    def test_recent_files_are_unique_newest_first_and_capped(self):
        for i in range(RECENT_LIMIT + 4):
            self.st.add_recent_file(f"/tmp/f{i}.py")
        self.st.add_recent_file("/tmp/f5.py")
        recent = self.st.load_settings()["recent_files"]
        self.assertEqual(recent[0], "/tmp/f5.py")
        self.assertEqual(len(recent), RECENT_LIMIT)
        self.assertEqual(len(set(recent)), len(recent))
        self.assertEqual(self.st.load_settings()["last_folder"], "/tmp")

    def test_history_add_and_dedupe(self):
        code = SAMPLES["Python"]
        data = analyze(code)
        self.assertIsNotNone(self.st.add_history(code, data, "Sample: Python"))
        self.assertIsNone(self.st.add_history(code, data, "Sample: Python"))     # same as newest
        h = self.st.load_history()
        self.assertEqual(len(h), 1)
        self.assertEqual(h[0]["result"], "Python")
        self.assertEqual(h[0]["code"], code)

    def test_history_cap_and_order(self):
        for i in range(HISTORY_LIMIT + 5):
            code = f"x = {i}\nprint(x)\n"
            self.st.add_history(code, analyze(code))
        h = self.st.load_history()
        self.assertEqual(len(h), HISTORY_LIMIT)
        self.assertIn(f"x = {HISTORY_LIMIT + 4}", h[0]["code"])

    def test_history_off_and_clear(self):
        self.st.save_settings(history_enabled=False)
        self.assertIsNone(self.st.add_history("x = 1", analyze("x = 1")))
        self.st.save_settings(history_enabled=True)
        self.st.add_history("x = 1\nprint(x)", analyze("x = 1\nprint(x)"))
        self.st.clear_history()
        self.assertEqual(self.st.load_history(), [])

    def test_unwritable_home_never_raises(self):
        blocker = Path(self.tmp.name) / "file"
        blocker.write_text("x")
        st = Storage(blocker / "inside")             # a path below a file cannot be created
        st.save_settings(theme="light")
        self.assertTrue(st.last_error)
        self.assertEqual(st.load_settings()["theme"], "dark")


class ReportTests(unittest.TestCase):
    def test_json_is_valid_and_has_top3(self):
        d = analyze(SAMPLES["Rust"])
        obj = json.loads(report.to_json(d, "x.rs"))
        self.assertEqual(obj["language"], "Rust")
        self.assertEqual(len(obj["top3"]), 3)
        self.assertEqual(obj["source"], "x.rs")

    def test_text_report_mentions_result_and_warnings(self):
        d = analyze("print('hello')")
        text = report.to_text(d)
        self.assertIn("Python", text)
        self.assertIn("Very little evidence", text)

    def test_headline_for_non_languages(self):
        self.assertIn("plain text", report.headline(analyze("The quick brown fox is in the house and not here")))
        self.assertIn("Unknown", report.headline(analyze("")))

    def test_save_report_picks_format_from_extension(self):
        d = analyze(SAMPLES["C"])
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(report.save_report(d, os.path.join(tmp, "a.json")), "json")
            self.assertEqual(report.save_report(d, os.path.join(tmp, "a.txt")), "txt")
            with open(os.path.join(tmp, "a.json"), encoding="utf-8") as f:
                json.load(f)


class EvaluateTests(unittest.TestCase):
    def test_dataset_runs_and_has_no_wrong_language(self):
        r = evaluate.evaluate_dataset()
        self.assertGreater(r["total"], 50)
        self.assertGreaterEqual(r["accuracy"], 0.9)
        # abstaining ("Unknown") or a LOW-confidence guess on a truly ambiguous snippet is fine;
        # a confident wrong language is not
        wrong = [m for m in r["mistakes"]
                 if m["predicted"] not in ("Unknown", "Not sure", "Not code") and m["confidence"] != "Low"]
        self.assertEqual(wrong, [])

    def test_report_text_and_csv(self):
        r = evaluate.evaluate_dataset()
        self.assertIn("CONFUSION MATRIX", evaluate.format_report(r))
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "m.csv")
            evaluate.write_csv(r, p)
            with open(p, encoding="utf-8") as f:
                self.assertTrue(f.read().startswith("actual"))

    def test_missing_dataset(self):
        with self.assertRaises(FileNotFoundError):
            evaluate.evaluate_dataset("/nonexistent/dataset")


if __name__ == "__main__":
    unittest.main()
