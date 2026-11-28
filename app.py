# ============================================================
# app.py - LangX website (runs on YOUR computer, no internet, no pip install)
#
#   python app.py              start and open the browser
#   python app.py --port 9000  use another port
#   python app.py --no-browser start without opening the browser
# On macOS/Linux use  python3  instead of  python.
#
# Only the Python standard library is used. The server listens on 127.0.0.1
# (this computer only), so nobody else on the network can reach it.
# ============================================================

import argparse
import json
import mimetypes
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import engine
import evaluate
import report
from engine import LANG_INFO, LANGUAGES, analyze, read_text_file

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATASET = ROOT / "dataset"
MAX_BODY = 3 * 1024 * 1024          # 3 MB per request
TOKEN_LIMIT = 400                   # tokens sent to the browser (the rest are only counted)

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")

_eval_cache = {}
_eval_lock = threading.Lock()


def public_result(data, source=None):
    """The analysis as JSON for the browser (never huge)."""
    winner = data["winner"]
    top_matches = []
    if winner:
        top_matches = sorted(data["matches"][winner].items(), key=lambda kv: -kv[1])[:14]
    keyword_points = {w: engine.keyword_points(winner, w) for w, _ in top_matches} if winner else {}
    return {
        "result": data["result"],
        "winner": winner,
        "headline": report.headline(data),
        "confidence": data["confidence"],
        "percent": round(data["percent"], 1),
        "margin": round(data["margin"], 1),
        "ranking": [{"lang": r["lang"], "score": r["score"], "share": round(r["share"], 1)} for r in data["ranking"]],
        "alternatives": data["alternatives"],
        "tie": list(data["tie"]),
        "warnings": data["warnings"],
        "syntax_issues": data["syntax_issues"],
        "stats": data["stats"],
        "kinds": data["kinds"],
        "patterns": [{"pattern": d, "lang": l, "points": p} for d, l, p in data["hits"]],
        "structure": [list(r) for r in data["struct_rows"]],
        "keywords": [{"word": w, "count": c, "points": keyword_points.get(w, 0)} for w, c in top_matches],
        "tokens": [list(t) for t in data["tokens"][:TOKEN_LIMIT]],
        "token_total": len(data["tokens"]),
        "clean": data["clean"][:20000],
        "balanced": data["balanced"],
        "extension_hint": data["extension_hint"],
        "shebang_hint": data["shebang_hint"],
        "truncated": data["truncated"],
        "empty": data["empty"],
        "python_mode": data["python_mode"],
        "source": source,
    }


def languages_info():
    return [{"name": n, "color": LANG_INFO[n]["color"], "short": LANG_INFO[n]["short"],
             "extensions": LANG_INFO[n]["extensions"], "sample": LANG_INFO[n]["sample"]} for n in LANGUAGES]


def evaluation():
    with _eval_lock:
        if "r" not in _eval_cache:
            r = evaluate.evaluate_dataset(DATASET)
            _eval_cache["r"] = {k: r[k] for k in ("accuracy", "top2_accuracy", "total", "correct", "labels",
                                                  "columns", "matrix", "per_class", "confused", "mistakes")}
        return _eval_cache["r"]


class Handler(BaseHTTPRequestHandler):
    server_version = "LangX/3.0"

    def log_message(self, fmt, *args):            # keep the terminal quiet
        pass

    # ---------- helpers ----------
    def _send(self, status, body, ctype, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, status=200):
        self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, status, message):
        self._json({"error": message}, status)

    def _body_json(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            raise ValueError("Bad Content-Length")
        if length > MAX_BODY:
            left = min(length, 20 * 1024 * 1024)          # read (and drop) the upload so the browser sees our answer
            while left > 0:
                chunk = self.rfile.read(min(65536, left))
                if not chunk:
                    break
                left -= len(chunk)
            raise OverflowError
        raw = self.rfile.read(length) if length else b""
        data = json.loads(raw.decode("utf-8")) if raw else {}
        if not isinstance(data, dict):
            raise ValueError("Body must be a JSON object")
        return data

    # ---------- routes ----------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            path = unquote(urlparse(self.path).path)
            if path == "/api/info":
                return self._json({"version": engine.ENGINE_VERSION, "languages": languages_info(),
                                   "max_chars": engine.SETTINGS["max_chars"]})
            if path == "/api/evaluate":
                return self._json(evaluation())
            if path.startswith("/api/"):
                return self._error(404, "Unknown API route")
            self._static(path)
        except Exception as err:                    # never let one request kill the server
            self._error(500, f"Server error: {err}")

    def do_POST(self):
        try:
            path = urlparse(self.path).path
            try:
                body = self._body_json()
            except OverflowError:
                return self._error(413, "That is too large (limit 3 MB). Paste a shorter piece of code.")
            except (ValueError, UnicodeDecodeError):
                return self._error(400, "The request was not valid JSON.")
            code = body.get("code", "")
            filename = body.get("filename") or None
            if not isinstance(code, str) or (filename is not None and not isinstance(filename, str)):
                return self._error(400, "'code' and 'filename' must be text.")
            if path == "/api/analyze":
                data = analyze(code, filename)
                return self._json(public_result(data, filename))
            if path == "/api/report":
                fmt = "json" if body.get("format") == "json" else "txt"
                data = analyze(code, filename)
                text = report.to_json(data, filename) if fmt == "json" else report.to_text(data, filename)
                return self._json({"filename": f"langx-report.{fmt}", "text": text})
            self._error(404, "Unknown API route")
        except Exception as err:
            self._error(500, f"Server error: {err}")

    def _static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        target = (WEB / path.lstrip("/")).resolve()
        if WEB.resolve() not in target.parents and target != WEB.resolve():
            return self._error(403, "Forbidden")
        if not target.is_file():
            return self._error(404, "Page not found")
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self._send(HTTPStatus.OK, target.read_bytes(), ctype)


def make_server(host, port):
    """Try the wanted port, then the next ones, so 'address already in use' never stops the app."""
    ThreadingHTTPServer.daemon_threads = True
    last = None
    for p in [port] + list(range(port + 1, port + 30)) + [0]:
        try:
            return ThreadingHTTPServer((host, p), Handler)
        except OSError as err:
            last = err
    raise last


def main(argv=None):
    ap = argparse.ArgumentParser(description="LangX website - programming language detector")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser automatically")
    args = ap.parse_args(argv)

    if not (WEB / "index.html").is_file():
        print("Cannot find the 'web' folder next to app.py. Keep all project files together.", file=sys.stderr)
        return 1
    try:
        server = make_server("127.0.0.1", args.port)
    except OSError as err:
        print(f"Could not start the server: {err}", file=sys.stderr)
        return 1
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"LangX is running at {url}")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Bye!")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
