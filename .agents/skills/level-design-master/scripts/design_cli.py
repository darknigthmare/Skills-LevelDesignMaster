"""Interface commune aux analyses d’un seul document JSON, en Python 3.9+."""

import argparse
import json
from pathlib import Path
import sys

from audit import check, unique


def integer(value, key, low=0, high=1_000_000_000):
    check(type(value) is int and low <= value <= high, f"{key} doit être un entier de {low} à {high}")
    return value


def finish(name, issues, **values):
    return dict(name=name, status="review" if issues else "within_model", issues=issues, **values)


def run(analyze, render, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        data = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        report = analyze(data)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        else:
            print(report["name"] + " • " + report["status"])
            print(render(report))
            for issue in report["issues"]:
                print(f"[{issue['code']}] {issue['detail']}")
        return int(bool(report["issues"]))
    except (OSError, ValueError, ArithmeticError, RecursionError) as err:
        print(f"Entrée invalide • {err}", file=sys.stderr)
        return 2
