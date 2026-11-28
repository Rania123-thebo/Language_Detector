# ============================================================
# report.py - turn a detection result into text / JSON (export + copy button)
# ============================================================

import json
from datetime import datetime

from engine import ENGINE_VERSION


def summary(data, source=None):
    """A clean, JSON-friendly dict (no huge token list)."""
    return {
        "engine_version": ENGINE_VERSION,
        "time": datetime.now().isoformat(timespec="seconds"),
        "source": source or data.get("source") or "pasted code",
        "result": data["result"],
        "language": data["winner"],
        "confidence": data["confidence"],
        "share_percent": round(data["percent"], 1),
        "margin_percent": round(data["margin"], 1),
        "warnings": list(data["warnings"]),
        "top3": [{"language": r["lang"], "score": r["score"], "share_percent": round(r["share"], 1)}
                 for r in data["ranking"][:3]],
        "scores": dict(data["scores"]),
        "stats": dict(data["stats"]),
        "patterns": [{"pattern": d, "language": l, "points": p} for d, l, p in data["hits"]],
        "syntax_issues": list(data["syntax_issues"]),
        "braces_balanced": data["balanced"],
        "extension_hint": list(data["extension_hint"]),
    }


def to_json(data, source=None):
    return json.dumps(summary(data, source), indent=2, ensure_ascii=False)


def headline(data):
    """One line, e.g. 'Python (High confidence, 85.0% share)'."""
    if data["winner"]:
        return f"{data['winner']} ({data['confidence']} confidence, {data['percent']:.1f}% share)"
    return {"Unknown": "Unknown - doesn't match any supported language",
            "Not sure": f"Not sure - tie between {data['tie'][0]} and {data['tie'][1]}",
            "Not code": "Not code - looks like plain text"}.get(data["result"], data["result"])


def to_text(data, source=None):
    s = summary(data, source)
    lines = ["LangX detection report",
             f"Time:    {s['time']}",
             f"Source:  {s['source']}",
             f"Result:  {headline(data)}",
             f"Margin:  {s['margin_percent']}% between 1st and 2nd"]
    lines.append("")
    lines.append("Top 3")
    for i, r in enumerate(s["top3"], 1):
        lines.append(f"  {i}. {r['language']:<11} {r['score']:>4} pts   {r['share_percent']:>5.1f}%")
    if s["warnings"]:
        lines.append("")
        lines.append("Warnings")
        lines += [f"  - {w}" for w in s["warnings"]]
    lines.append("")
    lines.append("Code stats")
    lines += [f"  {k:<20} {v}" for k, v in s["stats"].items()]
    if s["syntax_issues"]:
        lines.append("")
        lines.append("Syntax issues")
        lines += [f"  line {i['line']:<5} {i['message']}" for i in s["syntax_issues"]]
    if s["patterns"]:
        lines.append("")
        lines.append("Patterns found")
        lines += [f"  {p['language']:<11} +{p['points']:<3} {p['pattern']}" for p in s["patterns"]]
    return "\n".join(lines) + "\n"


def save_report(data, path, source=None):
    """Write a .json or .txt report (decided by the file extension). Returns the format used."""
    path = str(path)
    as_json = path.lower().endswith(".json")
    text = to_json(data, source) if as_json else to_text(data, source)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return "json" if as_json else "txt"
