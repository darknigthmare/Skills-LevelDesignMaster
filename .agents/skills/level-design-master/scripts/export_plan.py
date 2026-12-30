"""Créer un nouveau plan JSON à partir d'une proposition conforme aux contraintes."""

import argparse
import json
from pathlib import Path
import sys
import audit
import extensions


def export(source, output):
    audit.check(output.suffix.lower() == ".json", "Destination JSON requise")
    spec = json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=audit.unique)
    result = extensions.audit(spec)
    if result["issues"]:
        return result
    plan = result["proposal"]["plan"]
    audit.check(not audit.audit(plan)["issues"], "Réexamen du plan en échec")
    text = json.dumps(plan, ensure_ascii=False, allow_nan=False, indent=2)
    with output.open("x", encoding="utf-8") as file:
        file.write(text + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = export(args.source, args.output)
        if result["issues"]:
            for issue in result["issues"]:
                print(f"[{issue['code']}] {issue['detail']}")
            return 1
        print(f"Plan proposé • {args.output} • vérifier la mise en œuvre dans le moteur")
        return 0
    except (ValueError, ArithmeticError, OSError, RecursionError) as error:
        print(f"Export impossible • {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
