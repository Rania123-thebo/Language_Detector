import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app


class WebApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, path, body=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def test_home_page_and_assets(self):
        for path, kind in (("/", "text/html"), ("/style.css", "text/css"), ("/app.js", "javascript")):
            status, body, headers = self.call(path)
            self.assertEqual(status, 200, path)
            self.assertIn(kind, headers["Content-Type"])

    def test_analyze(self):
        status, body, _ = self.call("/api/analyze", {"code": "def f():\n    return 1\n", "filename": "a.py"})
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(data["winner"], "Python")

    def test_bad_requests_never_crash(self):
        self.assertEqual(self.call("/api/analyze", raw=b"{not json")[0], 400)
        self.assertEqual(self.call("/api/analyze", {"code": 5})[0], 400)
        self.assertEqual(self.call("/api/analyze", raw=b"[1,2]")[0], 400)
        self.assertEqual(self.call("/api/nothing")[0], 404)
        self.assertEqual(self.call("/nope.html")[0], 404)
        self.assertEqual(self.call("/api/analyze", {"code": ""})[0], 200)
        self.assertEqual(self.call("/api/analyze", raw=b"")[0], 200)

    def test_path_traversal_blocked(self):
        for p in ("/../app.py", "/..%2fapp.py", "/%2e%2e/engine.py"):
            status, body, _ = self.call(p)
            self.assertIn(status, (403, 404), p)
            self.assertNotIn(b"ThreadingHTTPServer", body)

    def test_too_large(self):
        big = json.dumps({"code": "x" * (app.MAX_BODY + 10)}).encode()
        self.assertEqual(self.call("/api/analyze", raw=big)[0], 413)

    def test_report_info_evaluate(self):
        s, b, _ = self.call("/api/report", {"code": "SELECT 1;", "format": "json"})
        self.assertEqual(s, 200)
        json.loads(json.loads(b)["text"])
        self.assertEqual(len(json.loads(self.call("/api/info")[1])["languages"]), 18)
        self.assertGreater(json.loads(self.call("/api/evaluate")[1])["accuracy"], 0.9)


if __name__ == "__main__":
    unittest.main()
