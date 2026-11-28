# ============================================================
# Programming Language Detector - main.py  (terminal version)
#
#   python main.py                       interactive menu
#   python main.py samples/test.cpp      detect one or more files
#   cat code.py | python main.py -       read code from a pipe
#   python main.py a.py --json           machine readable output
#   python main.py a.py --export r.txt   save a report (.txt or .json)
#   python main.py a.py -q               only print the language
#   python main.py a.py -v               also print tokens and scores
#   python main.py --history             show past detections
#   python main.py --evaluate            accuracy report + confusion matrix
#   python main.py --web                 open the website version (same as: python app.py)
# On macOS/Linux use  python3  instead of  python.
# ============================================================

import argparse
import sys
from pathlib import Path

from engine import analyze, read_text_file
from report import headline, save_report, summary
from storage import storage


def read_code():
    print("How do you want to give the code?")
    print("  1 = Paste it here")
    print("  2 = Read it from a file")
    choice = input("Enter 1 or 2: ").strip()

    if choice == "2":
        name = input("Enter file path (example: samples/test.cpp): ").strip().strip('"')
        path = Path(name).expanduser()
        try:
            return read_text_file(path), path
        except OSError:
            print(f"Could not open: {path}")
            return "", None

    print("Paste your code below.")
    print("When finished, type END on a new line and press Enter.")
    print()
    lines = []
    while True:
        line = input()
        if line.strip() == "END":
            break
        lines.append(line)
    return "\n".join(lines), None


def show(data, verbose=False, top=3):
    print()
    if verbose:
        print("--- Tokens ---")
        for text, kind in data["tokens"]:
            print(f"{text:15} {kind}")
        print("Total tokens:", len(data["tokens"]))
        print()

    print("Braces balanced:", "Yes" if data["balanced"] else "No")
    print()
    print(f"--- Top {top} ---")
    for i, r in enumerate(data["ranking"][:top], 1):
        print(f"{i}. {r['lang']:<11} {r['score']:>4} pts  {r['share']:>5.1f}%")
    if verbose:
        print()
        print("--- All scores ---")
        for lang, points in data["scores"].items():
            print(f"{lang:<11} {points}")

    print()
    print("Result:", headline(data))
    for warning in data["warnings"]:
        print("  ! " + warning)
    if data["syntax_issues"]:
        print()
        print("--- Syntax issues ---")
        for issue in data["syntax_issues"][:20]:
            print(f"  line {issue['line']:<5} {issue['message']}")
    if verbose:
        print()
        print("--- Code stats ---")
        for key, value in data["stats"].items():
            print(f"  {key:<20} {value}")


def remember(code, data, source, enabled):
    if enabled:
        storage.add_history(code, data, source)


def run_files(args):
    paths = args.inputs
    results = []
    for name in paths:
        if name == "-":
            code, source, fname = sys.stdin.read(), "stdin", None
        else:
            path = Path(name).expanduser()
            try:
                code = read_text_file(path)
            except OSError as err:
                print(f"Could not open {path}: {err}", file=sys.stderr)
                results.append(None)
                continue
            source, fname = str(path), path.name
        data = analyze(code, fname)
        remember(code, data, source, not args.no_history)
        if fname:
            storage.add_recent_file(Path(name).expanduser().resolve())
        results.append((source, data))

    good = [r for r in results if r]
    if args.export:
        if len(good) != 1:
            print("--export needs exactly one input", file=sys.stderr)
            return 2
        kind = save_report(good[0][1], args.export, good[0][0])
        print(f"Saved {kind.upper()} report: {args.export}")

    if args.json:
        import json
        out = [summary(d, s) for s, d in good]
        print(json.dumps(out[0] if len(out) == 1 else out, indent=2, ensure_ascii=False))
    elif args.quiet:
        for source, data in good:
            label = data["winner"] or data["result"]
            print(label if len(good) == 1 else f"{source}: {label}")
    else:
        for source, data in good:
            if len(good) > 1:
                print()
                print("=" * 40)
                print(source)
            show(data, args.verbose, args.top)
    return 0 if len(good) == len(results) else 1


def show_history():
    entries = storage.load_history()
    if not entries:
        print("History is empty.")
        return
    print(f"{'Time':<20}{'Result':<12}{'Conf.':<8}{'Source':<28}Preview")
    for e in entries:
        print(f"{e['time'].replace('T', ' '):<20}{e['result']:<12}{e['confidence']:<8}"
              f"{str(e['source'])[-26:]:<28}{e['preview']}")


def interactive(args):
    print("=== Programming Language Detector ===")
    print()
    try:
        while True:
            code, path = read_code()
            if code.strip():
                data = analyze(code, path.name if path else None)
                remember(code, data, str(path) if path else "Pasted code", not args.no_history)
                show(data, args.verbose, args.top)
            print()
            again = input("Check another code? (y/n): ")
            if again.strip().lower() != "y":
                break
            print()
            print("-" * 40)
    except (EOFError, KeyboardInterrupt):
        print()
    print("Goodbye!")


def main(argv=None):
    ap = argparse.ArgumentParser(description="LangX - programming language detector")
    ap.add_argument("inputs", nargs="*", help="files to check ('-' = read stdin)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--export", metavar="FILE", help="save a report (.json or .txt)")
    ap.add_argument("-q", "--quiet", action="store_true", help="print only the language name")
    ap.add_argument("-v", "--verbose", action="store_true", help="also print tokens, all scores and stats")
    ap.add_argument("--top", type=int, default=3, metavar="N", help="how many ranked languages to show (default 3)")
    ap.add_argument("--no-history", action="store_true", help="do not save this detection to the history")
    ap.add_argument("--history", action="store_true", help="show the saved history and exit")
    ap.add_argument("--clear-history", action="store_true", help="delete the saved history and exit")
    ap.add_argument("--web", action="store_true", help="open the website version in your browser")
    ap.add_argument("--evaluate", action="store_true", help="run the accuracy report on dataset/ and exit")
    args = ap.parse_args(argv)
    args.top = max(1, args.top)

    if args.web:
        import app
        return app.main([])
    if args.evaluate:
        import evaluate
        return evaluate.main([])
    if args.clear_history:
        storage.clear_history()
        print("History cleared.")
        return 0
    if args.history:
        show_history()
        return 0
    if args.inputs:
        return run_files(args)
    if not sys.stdin.isatty():                       # code piped in:  cat x.py | python main.py
        args.inputs = ["-"]
        return run_files(args)
    interactive(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
