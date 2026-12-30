"""Vérifier le passage de gabarits dans un profil de circulation 3D."""

import argparse
import json
import math
import sys
from pathlib import Path

from audit import check, fields, named, number, unique


def validate(plan):
    fields(plan, "name unit stations sections postures trips", "side_margin head_margin", "Plan")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    for k in ("side_margin", "head_margin"):
        number(plan.get(k, 0), k)
    for k in ("postures", "trips"):
        table = plan[k]
        check(isinstance(table, dict) and table and all(map(named, table)), f"Table requise • {k}")
    for key, p in plan["postures"].items():
        fields(p, "width height max_step_up max_step_down max_up_deg max_down_deg min_tread", "", key)
        for k, v in p.items():
            number(v, key + "." + k, k in ("width", "height"))
        check(max(p["max_up_deg"], p["max_down_deg"]) < 90, f"Pente invalide • {key}")
        check(math.isfinite(p["width"] + 2*plan.get("side_margin", 0)) and
              math.isfinite(p["height"] + plan.get("head_margin", 0)), f"Gabarit hors limites • {key}")
    stops, sections = plan["stations"], plan["sections"]
    check(isinstance(stops, list) and isinstance(sections, list) and
          len(stops) == len(sections) + 1 and sections, "Une section entre chaque paire de stations")
    names = set()
    for i, stop in enumerate(stops):
        fields(stop, "name at width headroom", "change", f"stations[{i}]")
        check(isinstance(stop["at"], list) and len(stop["at"]) == 3 and
              all(type(x) in (float, int) and math.isfinite(x) for x in stop["at"]),
              f"Position [x, y, z] invalide • station {i}")
        check(type(stop.get("change", False)) is bool, f"Changement invalide • station {i}")
    for i, section in enumerate(sections):
        fields(section, "name width headroom", "steps", f"sections[{i}]")
        check(type(section.get("steps", 0)) is int and 0 <= section.get("steps", 0) <= 100000,
              f"Nombre de marches invalide • section {i}")
    for part in stops + sections:
        key = part["name"]
        check(named(key) and key not in names, "Noms distincts requis pour les stations et les sections")
        names.add(key)
        for k in ("width", "headroom"):
            number(part[k], key + "." + k, True)
    work = 0
    for name, trip in plan["trips"].items():
        fields(trip, "start finish allowed reverse", "", name)
        allowed = trip["allowed"]
        check(isinstance(allowed, list) and all(named(k) and k in plan["postures"] for k in allowed)
              and len(set(allowed)) == len(allowed) and trip["start"] in allowed
              and trip["finish"] in allowed, f"Postures invalides • {name}")
        check(type(trip["reverse"]) is bool, f"Sens invalide • {name}")
        work += len(stops)*len(allowed)
        check(work <= 200_000, "Plus de 200 000 combinaisons. Découper le profil par secteurs.")


def profile(stops, sections):
    for a, b, section in zip(stops, stops[1:], sections):
        dx, dy, dz = (end - start for start, end in zip(a["at"], b["at"]))
        run = math.hypot(dx, dz)
        number(run, section["name"] + ".run", True)
        check(math.isfinite(dy), "Hauteur hors limites")
        steps = section.get("steps", 0)
        check(not steps or dy, f"Escalier sans dénivelé • {section['name']}")
        yield dict(name=section["name"], run=run, rise=dy, steps=steps,
                   slope_deg=None if steps else math.degrees(math.atan2(dy, run)),
                   step=dy/steps if steps else None, tread=run/steps if steps else None)


def inspect(plan, trip):
    direction = -1 if trip["reverse"] else 1
    stops = plan["stations"][::direction]
    sections = plan["sections"][::direction]
    legs = list(profile(stops, sections))
    run = math.fsum(s["run"] for s in legs)
    report = dict(passable=False, run=run, sections=legs, changes=[], blocked_at=None,
                  min_free=None, failures={})

    def test(value, label, reasons, code):
        if value < -1e-9:
            reasons.append(dict(code=code, detail=f"{label} • déficit de {-value:.4g}"))

    def space(part, pose, reasons):
        side = (part["width"] - pose["width"])/2 - plan.get("side_margin", 0)
        head = part["headroom"] - pose["height"] - plan.get("head_margin", 0)
        test(side, part["name"] + " • par côté", reasons, "WIDTH")
        test(head, part["name"] + " • en hauteur", reasons, "HEADROOM")
        return min(side, head)

    def gradient(leg, pose, reasons):
        up = leg["rise"] > 0
        if leg["steps"]:
            cap = pose["max_step_up"] if up else pose["max_step_down"]
            test(cap - abs(leg["step"]), leg["name"] + " • hauteur de marche",
                 reasons, "STEP_UP" if up else "STEP_DOWN")
            test(leg["tread"] - pose["min_tread"], leg["name"] + " • giron", reasons, "TREAD")
        else:
            cap = pose["max_up_deg"] if up else pose["max_down_deg"]
            test(cap - abs(leg["slope_deg"]), leg["name"] + " • pente en degrés", reasons, "SLOPE")

    def fail(where, failures):
        report.update(blocked_at=where, failures=failures)
        return report

    initial, finish = trip["start"], trip["finish"]
    problems = []
    minimum = space(stops[0], plan["postures"][initial], problems)
    if problems:
        return fail(stops[0]["name"], {initial: problems})
    # Coût principal en changements, puis plus grande marge libre minimale.
    states = {initial: (0, -minimum)}
    history = []
    for i, stop in enumerate(stops):
        last = i == len(legs)
        following, previous, failures = {}, {}, {}
        best = min(states, key=states.get)
        for key in ([finish] if last else trip["allowed"]):
            pose, reasons = plan["postures"][key], []
            free = space(stop, pose, reasons)
            if not last:
                free = min(free, space(sections[i], pose, reasons),
                           space(stops[i+1], pose, reasons))
                gradient(legs[i], pose, reasons)
            if not stop.get("change") and key not in states:
                reasons.append(dict(code="POSTURE", detail=stop["name"] + " • changement interdit"))
            if reasons:
                failures[key] = reasons
                continue
            candidates = [best] if stop.get("change") else []
            if key in states:
                candidates.append(key)
            options = []
            for prev in candidates:
                count, negative_free = states[prev]
                options.append((count + int(prev != key), max(negative_free, -free), prev))
            count, negative_free, prev = min(options)
            following[key] = count, negative_free
            previous[key] = prev
        if not following:
            return fail(stop["name"] if last else sections[i]["name"], failures)
        history.append(previous)
        states = following

    current = finish
    for i in reversed(range(len(stops))):
        prev = history[i][current]
        if i < len(legs):
            legs[i]["posture"] = current
        if prev != current:
            report["changes"].append(dict(station=stops[i]["name"], before=prev, after=current))
        current = prev
    report["changes"].reverse()
    report.update(passable=True, min_free=max(0, -states[finish][1]))
    return report


def audit(plan):
    validate(plan)
    issues, trips = [], {}
    for key, trip in plan["trips"].items():
        result = trips[key] = inspect(plan, trip)
        for posture, reasons in result["failures"].items():
            for reason in reasons:
                issues.append(dict(code=reason["code"], detail=f"{key} • {posture} • {reason['detail']}"))
    return dict(name=plan["name"], unit=plan["unit"], trips=trips, issues=issues,
                status="review" if issues else "within_model")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        report = audit(plan)
    except (ValueError, ArithmeticError, RecursionError, OSError) as exc:
        print(f"Profil invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        print(report["name"])
        for name, trip in report["trips"].items():
            if trip["passable"]:
                print(f"{name} • marge minimale {trip['min_free']:.4g} {report['unit']}")
                print("  " + " → ".join(s["posture"] for s in trip["sections"]))
                for change in trip["changes"]:
                    print(f"  {change['station']} • {change['before']} → {change['after']}")
            else:
                print(f"{name} • passage impossible • {trip['blocked_at']}")
        for issue in report["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
