# ============================================================
# evaluate.py - accuracy report + confusion matrix
#
# Runs the detector on every file in  dataset/<Language>/*  (the folder
# name is the correct answer) and shows how often it is right and
# which languages get mixed up.
#
#   python evaluate.py                    text report
#   python evaluate.py --json             machine readable
#   python evaluate.py --csv matrix.csv   confusion matrix as CSV
#   python evaluate.py --dataset my_folder --with-extension
# ============================================================

import argparse
import csv
import json
import sys
from pathlib import Path

from engine import LANGUAGES, NOT_CODE_LABELS, analyze, read_text_file

DEFAULT_DATASET = Path(__file__).with_name("dataset")


def evaluate_dataset(dataset=DEFAULT_DATASET, with_extension=False):
    """Returns a dict: accuracy, per-language precision/recall/F1, confusion matrix, mistakes."""
    dataset = Path(dataset)
    if not dataset.is_dir():
        raise FileNotFoundError(f"Dataset folder not found: {dataset}")

    actual_labels = [d.name for d in sorted(dataset.iterdir()) if d.is_dir() and d.name in LANGUAGES]
    actual_labels.sort(key=LANGUAGES.index)
    skipped = [d.name for d in sorted(dataset.iterdir()) if d.is_dir() and d.name not in LANGUAGES]
    columns = list(LANGUAGES) + list(NOT_CODE_LABELS)
    matrix = {a: {p: 0 for p in columns} for a in actual_labels}
    mistakes, top2_ok, total = [], 0, 0

    for lang in actual_labels:
        for path in sorted((dataset / lang).iterdir()):
            if not path.is_file():
                continue
            data = analyze(read_text_file(path), path.name if with_extension else None)
            predicted = data["result"]
            matrix[lang][predicted] += 1
            total += 1
            if predicted == lang:
                pass
            else:
                mistakes.append({"file": f"{lang}/{path.name}", "actual": lang, "predicted": predicted,
                                 "confidence": data["confidence"]})
            if lang in [r["lang"] for r in data["ranking"][:2]] and data["total"]:
                top2_ok += 1

    correct = sum(matrix[l][l] for l in actual_labels)
    per_class = {}
    for lang in actual_labels:
        tp = matrix[lang][lang]
        fn = sum(matrix[lang].values()) - tp
        fp = sum(matrix[a][lang] for a in actual_labels if a != lang)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[lang] = {"files": tp + fn, "correct": tp, "precision": precision,
                           "recall": recall, "f1": f1}

    confused = {}
    for a in actual_labels:
        for p in columns:
            if p != a and matrix[a][p]:
                confused[f"{a} -> {p}"] = matrix[a][p]
    confused = dict(sorted(confused.items(), key=lambda kv: -kv[1]))

    return {"total": total, "correct": correct,
            "accuracy": correct / total if total else 0.0,
            "top2_accuracy": top2_ok / total if total else 0.0,
            "labels": actual_labels, "columns": columns, "matrix": matrix,
            "per_class": per_class, "confused": confused, "mistakes": mistakes,
            "skipped_folders": skipped, "with_extension": with_extension,
            "dataset": str(dataset)}


def format_report(result, width_short=5):
    """Plain-text report (used by the CLI and the GUI)."""
    r = result
    if not r["total"]:
        return "The dataset folder has no test files."
    lines = []
    lines.append("ACCURACY REPORT")
    lines.append(f"Dataset: {r['dataset']}   files: {r['total']}"
                 f"   (file extension hint {'ON' if r['with_extension'] else 'OFF'})")
    lines.append(f"Accuracy: {r['accuracy'] * 100:.1f}%  ({r['correct']}/{r['total']})"
                 f"      Top-2 accuracy: {r['top2_accuracy'] * 100:.1f}%")
    lines.append("")
    lines.append(f"{'Language':<12}{'Files':>6}{'Right':>7}{'Precision':>11}{'Recall':>9}{'F1':>7}")
    for lang in r["labels"]:
        c = r["per_class"][lang]
        lines.append(f"{lang:<12}{c['files']:>6}{c['correct']:>7}{c['precision'] * 100:>10.0f}%"
                     f"{c['recall'] * 100:>8.0f}%{c['f1'] * 100:>6.0f}%")
    lines.append("")
    lines.append("CONFUSION MATRIX  (rows = real language, columns = what LangX said)")
    shorts = {"Unknown": "Unk", "Not sure": "Ns", "Not code": "NC", "JavaScript": "JS", "Python": "Py", "Rust": "Rs"}
    cols = [c for c in r["columns"]
            if c in r["labels"] or any(r["matrix"][a][c] for a in r["labels"])]
    head = " " * 12 + "".join(f"{shorts.get(c, c)[:width_short]:>{width_short + 1}}" for c in cols)
    lines.append(head)
    for a in r["labels"]:
        cells = ""
        for c in cols:
            v = r["matrix"][a][c]
            cells += f"{(str(v) if v else '.'):>{width_short + 1}}"
        lines.append(f"{a:<12}{cells}")
    lines.append("")
    if r["confused"]:
        lines.append("MOST CONFUSED PAIRS")
        for pair, n in list(r["confused"].items())[:10]:
            lines.append(f"  {pair}: {n} file(s)")
    else:
        lines.append("No mistakes on this dataset.")
    if r["mistakes"]:
        lines.append("")
        lines.append("WRONG FILES")
        for m in r["mistakes"]:
            lines.append(f"  {m['file']:<24} said {m['predicted']} ({m['confidence']})")
    if r["skipped_folders"]:
        lines.append("")
        lines.append("Ignored folders (not a language in languages.json): " + ", ".join(r["skipped_folders"]))
    return "\n".join(lines)


def write_csv(result, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["actual \\ predicted"] + result["columns"])
        for a in result["labels"]:
            w.writerow([a] + [result["matrix"][a][c] for c in result["columns"]])


def main(argv=None):
    ap = argparse.ArgumentParser(description="LangX accuracy report and confusion matrix")
    ap.add_argument("--dataset", default=str(DEFAULT_DATASET), help="folder with one sub-folder per language")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--csv", metavar="FILE", help="also save the confusion matrix as CSV")
    ap.add_argument("--with-extension", action="store_true",
                    help="give the detector the file extension too (default: content only)")
    args = ap.parse_args(argv)
    try:
        result = evaluate_dataset(args.dataset, args.with_extension)
    except FileNotFoundError as err:
        print(err, file=sys.stderr)
        return 2
    if args.csv:
        write_csv(result, args.csv)
    print(json.dumps(result, indent=2) if args.json else format_report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
