"""Comparer deux répartitions sur le même sol, à déplacement identique."""

import argparse
import json
import math
import sys
from pathlib import Path

import coverage_map
from audit import check, named, unique


def compare(before, after, group):
    check(named(group), "Nom de groupe requis")
    left, right = (coverage_map.audit(p, include_times=True) for p in (before, after))
    for k in ("rows", "origin", "step", "speed", "unit", "moves", "starts"):
        check(before[k] == after[k], f"Conditions différentes • {k}")
    check(group in left["groups"] and group in right["groups"], f"Groupe absent • {group}")
    specs = [p["groups"][group] for p in (before, after)]
    check({k: v for k, v in specs[0].items() if k != "sites"} ==
          {k: v for k, v in specs[1].items() if k != "sites"}, "Règles ou seuils différents")
    a, b = [v["groups"][group] for v in (left, right)]
    w = len(before["rows"][0])

    def point(index):
        return [v + n*before["step"] for v, n in zip(before["origin"], (index % w, index // w))]

    changes = {key: 0 for key in ("faster", "slower", "same", "lost", "gained", "isolated")}
    worst = best = None
    for i, (tile, t1, t2) in enumerate(zip("".join(before["rows"]), a["times"], b["times"])):
        if tile == "#":
            continue
        if t1 is None or t2 is None:
            code = "isolated" if t1 is t2 else "lost" if t2 is None else "gained"
        else:
            delta = t2 - t1
            if math.isclose(t1, t2, rel_tol=1e-12, abs_tol=coverage_map.EPS):
                code = "same"
            elif delta > 0:
                code = "slower"
                if worst is None or delta > worst["delta_s"]:
                    worst = dict(at=point(i), delta_s=delta, before_s=t1, after_s=t2)
            else:
                code = "faster"
                if best is None or delta < best["delta_s"]:
                    best = dict(at=point(i), delta_s=delta, before_s=t1, after_s=t2)
        changes[code] += 1
    old, new = [s["sites"] for s in specs]
    moved = [{"id": k, "before": old.get(k), "after": new.get(k)}
             for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k)]
    reports = []
    for model, report, data in zip((before, after), (left, right), (a, b)):
        reports.append(dict(name=model["name"], sites=report["locations"][group],
                            **{k: v for k, v in data.items() if k not in ("bands", "sites")}))
    return dict(group=group, before=reports[0], after=reports[1], changes=changes,
                delta_points=b["coverage_pct"]-a["coverage_pct"], moved=moved,
                best=best, worst=worst, cells=left["cells"], starts=left["starts"],
                width=w, height=len(before["rows"]), origin=before["origin"],
                speed=before["speed"], step=before["step"], moves=before["moves"],
                unit=before["unit"], radius=specs[0].get("radius", 0), rows=before["rows"])


def page(report, note=""):
    template = Path(__file__).resolve().parents[1] / "assets" / "coverage-report.html"
    raw = json.dumps(dict(report, note=note), ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return template.read_text(encoding="utf-8").replace("__REPORT_DATA__", raw.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--group", required=True, help="Famille commune aux deux versions")
    parser.add_argument("--html", type=Path, help="Nouveau rapport interactif")
    parser.add_argument("--note", default="", help="Provenance, hypothèses et limites de l’essai")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plans = [json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
                 for p in (args.before, args.after)]
        report = compare(*plans, args.group)
        if args.html:
            check(args.html.suffix.lower() == ".html", "Extension .html requise")
            html = page(report, args.note)
            with args.html.open("x", encoding="utf-8") as file:
                file.write(html)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, allow_nan=False))
        else:
            for k in ("before", "after"):
                r = report[k]
                print(f"{r['name']} • {r['coverage_pct']:.2f} % en {r['within_s']:g} s • {len(r['sites'])} sites")
            print(f"Écart de couverture • {report['delta_points']:+.2f} points")
            for key, n in report["changes"].items():
                print(f"{key} • {n}")
        return 0
    except (OSError, ValueError, RecursionError, ArithmeticError) as err:
        print(f"Comparaison impossible • {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
