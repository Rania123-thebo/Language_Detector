# ============================================================
# storage.py - settings file + detection history (plain JSON)
#
# Files live in  ~/.langx/   (override with the LANGX_HOME environment variable):
#   settings.json   theme, motion on/off, last folder, recent files
#   history.json    past detections (newest first, at most 100)
#
# Nothing here can crash the app: a missing/corrupt file just means defaults,
# and a write that fails is remembered in  storage.last_error.
# ============================================================

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

DEFAULT_SETTINGS = {
    "theme": "dark",            # "dark" or "light"
    "motion": True,             # animation on/off
    "last_folder": "",          # folder used by the Open File dialog last time
    "recent_files": [],         # newest first
    "history_enabled": True,
}
RECENT_LIMIT = 8
HISTORY_LIMIT = 100
CODE_LIMIT = 8000               # characters of code stored per history entry (so it can be re-opened)


def default_home():
    env = os.environ.get("LANGX_HOME")
    return Path(env) if env else Path.home() / ".langx"


class Storage:
    def __init__(self, home=None):
        self.home = Path(home) if home else default_home()
        self.settings_path = self.home / "settings.json"
        self.history_path = self.home / "history.json"
        self.last_error = ""

    # ---------- low level ----------
    def _read(self, path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return default
        except (OSError, ValueError) as err:
            self.last_error = f"Could not read {path.name}: {err}"
            try:                                      # keep the broken file for inspection
                os.replace(path, path.with_suffix(".bad"))
            except OSError:
                pass
            return default

    def _write(self, path, value):
        try:
            self.home.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(value, f, indent=2, ensure_ascii=False)
            os.replace(tmp, path)                    # atomic: never a half-written file
            return True
        except OSError as err:
            self.last_error = f"Could not save {path.name}: {err}"
            return False

    # ---------- settings ----------
    def load_settings(self):
        data = self._read(self.settings_path, {})
        merged = dict(DEFAULT_SETTINGS)
        if isinstance(data, dict):
            for key, default in DEFAULT_SETTINGS.items():
                if key in data and isinstance(data[key], type(default)):
                    merged[key] = data[key]
        if merged["theme"] not in ("dark", "light"):
            merged["theme"] = "dark"
        merged["recent_files"] = [p for p in merged["recent_files"] if isinstance(p, str)][:RECENT_LIMIT]
        return merged

    def save_settings(self, **changes):
        settings = self.load_settings()
        settings.update(changes)
        self._write(self.settings_path, settings)
        return settings

    def add_recent_file(self, path):
        path = str(path)
        settings = self.load_settings()
        recent = [p for p in settings["recent_files"] if p != path]
        recent.insert(0, path)
        return self.save_settings(recent_files=recent[:RECENT_LIMIT],
                                  last_folder=str(Path(path).parent))

    def clear_recent_files(self):
        return self.save_settings(recent_files=[])

    # ---------- history ----------
    def load_history(self):
        data = self._read(self.history_path, [])
        if not isinstance(data, list):
            return []
        return [e for e in data if isinstance(e, dict) and "time" in e][:HISTORY_LIMIT]

    def add_history(self, code, data, source="Pasted code"):
        """Remember one detection. Returns the entry, or None if it was a repeat / history is off."""
        if not self.load_settings()["history_enabled"] or not code.strip():
            return None
        digest = hashlib.sha1(code.encode("utf-8", "ignore")).hexdigest()
        history = self.load_history()
        if history and history[0].get("sha1") == digest:
            return None                              # same code as the last entry
        first_line = next((ln.strip() for ln in code.splitlines() if ln.strip()), "")
        entry = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "source": source,
            "result": data["result"],
            "confidence": data["confidence"],
            "percent": round(data["percent"], 1),
            "lines": data["lines"],
            "preview": first_line[:60],
            "sha1": digest,
            "code": code[:CODE_LIMIT],
            "code_truncated": len(code) > CODE_LIMIT,
        }
        history.insert(0, entry)
        self._write(self.history_path, history[:HISTORY_LIMIT])
        return entry

    def clear_history(self):
        self._write(self.history_path, [])


# one shared instance for the app
storage = Storage()
