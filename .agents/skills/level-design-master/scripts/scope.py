"""Dimensionner les trajets avant construction. Voir references/dimensionnement.md."""
import argparse
import json
import math
import sys
from pathlib import Path

from audit import check, fields, named, number, unique


def coefficients(plan):
    fields(plan, "name unit distribution targets phases", "", "Plan")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    check(plan["distribution"] in ("time", "distance"), "Distribution attendue • time ou distance")
    t = plan["targets"]
    fields(t, "main_min_s main_max_s rush_min_s", "", "Cibles")
    for key, value in t.items():
        number(value, key, key != "rush_min_s")
    check(max(t["main_min_s"], t["rush_min_s"]) <= t["main_max_s"], "Bornes incohérentes")
    phases = plan["phases"]
    check(isinstance(phases, list) and phases, "Liste de phases vide ou invalide")
    names = set()
    for i, p in enumerate(phases):
        label = f"phases[{i}]"
        fields(p, "name speed rush_speed play_s low_play_s rush_play_s",
               "distance weight rush_fraction", label)
        check(named(p["name"]) and p["name"] not in names, f"Nom vide ou répété • {label}")
        names.add(p["name"])
        check(("weight" in p) != ("distance" in p), f"Choisir weight ou distance • {label}")
        for key in p.keys() - {"name"}:
            number(p[key], f"{label}.{key}", key in ("speed", "rush_speed", "weight"))
        check(p["rush_speed"] >= p["speed"], f"Vitesse rapide inférieure à la normale • {label}")
        check(p.get("rush_fraction", 1) <= 1, f"rush_fraction doit être entre 0 et 1 • {label}")
        check(max(p["low_play_s"], p["rush_play_s"]) <= p["play_s"],
              f"Durée réduite supérieure à play_s • {label}")

    total = math.fsum(p.get("weight", 0) for p in phases)
    result = []
    for p in phases:
        # Distance supplémentaire par seconde ou unité de longueur à distribuer.
        factor = 0
        if "weight" in p:
            scale = p["speed"] if plan["distribution"] == "time" else 1
            factor = number(p["weight"] * scale / total, "coefficient de distance", True)
        result.append((p, factor))
    return result


def margin(a, b):
    return 0 if math.isclose(a, b, rel_tol=1e-12) else a - b


def audit(plan):
    phases = coefficients(plan)
    t = plan["targets"]
    issues = []

    def scenario(x):
        rows = []
        for p, factor in phases:
            d = p.get("distance", 0) + factor * x
            rush_d = d * p.get("rush_fraction", 1)
            move, fast = d / p["speed"], rush_d / p["rush_speed"]
            rows.append(dict(name=p["name"], distance=d, rush_distance=rush_d,
                             travel_s=move, rush_travel_s=fast, active_s=move + p["play_s"],
                             low_active_s=move + p["low_play_s"], rush_active_s=fast + p["rush_play_s"]))
        totals = {k: number(math.fsum(row[k] for row in rows), k) for k in rows[0] if k != "name"}
        margins = dict(main_min_s=margin(totals["active_s"], t["main_min_s"]),
                       main_max_s=margin(t["main_max_s"], totals["active_s"]),
                       low_min_s=margin(totals["low_active_s"], t["main_min_s"]),
                       rush_min_s=margin(totals["rush_active_s"], t["rush_min_s"]))
        return dict(allocation=x, **totals, margins=margins, phases=rows)

    # Chaque durée vaut une constante (actions et distances fixes) plus une pente fois x.
    base = scenario(0)
    del base["phases"]
    normal = math.fsum(f / p["speed"] for p, f in phases)
    rush = math.fsum(f * p.get("rush_fraction", 1) / p["rush_speed"] for p, f in phases)
    number(normal, "pente normale", any(f for _, f in phases))
    number(rush, "pente rapide", any(f and p.get("rush_fraction", 1) for p, f in phases))

    def required(key, slope):
        deficit = -base["margins"][key]
        if deficit <= 0:
            return 0
        if not slope:
            return None
        return number(deficit / slope, key, True)

    lower = dict(main_min=required("main_min_s", normal),
                 low_min=required("low_min_s", normal),
                 rush_min=required("rush_min_s", rush))
    minimum = None if None in lower.values() else scenario(max(lower.values()))
    headroom = base["margins"]["main_max_s"]
    upper = None if headroom < 0 else number(headroom / normal if normal else 0, "borne supérieure")
    maximum = None if upper is None else scenario(upper)
    if maximum is None:
        issues.append(dict(code="MAIN_TOO_LONG",
                           detail=f"Actions et trajets fixes dépassent déjà le plafond de {-headroom:.2f} s"))
    # Même en consacrant tout le temps disponible au déplacement, quels minima manquent ?
    for key, code, label in (("main_min_s", "MAIN_SHORT", "Découverte"),
                             ("low_min_s", "LOW_SHORT", "Actions écourtées"),
                             ("rush_min_s", "RUSH_SHORT", "Parcours rapide")):
        if maximum is None:
            break
        gap = -maximum["margins"][key]
        if gap > 0:
            issues.append(dict(code=code, detail=f"{label} • déficit de {gap:.2f} s au plafond"))
    return dict(name=plan["name"], unit=plan["unit"], distribution=plan["distribution"],
                allocation_unit="s" if plan["distribution"] == "time" else plan["unit"],
                bounds=dict(**lower, main_max=upper), base=base, minimum=minimum, maximum=maximum,
                issues=issues, status="review" if issues else "within_model")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(plan)
    except (OSError, ValueError, OverflowError, RecursionError) as err:
        print(f"Plan invalide • {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(result["name"] + (" • contraintes incompatibles" if result["issues"] else " • estimation"))
        for key, label in (("minimum", "Pour satisfaire les minima"), ("maximum", "Au plafond principal")):
            r = result[key]
            if r is None:
                print(label + " • impossible")
                continue
            print(f"{label} • {r['distance']:.2f} {result['unit']} • découverte {r['active_s']:.2f} s "
                  f"• actions écourtées {r['low_active_s']:.2f} s • rapide {r['rush_active_s']:.2f} s")
            print("  Marges (s) • " + " • ".join(f"{k} {v:+.2f}" for k, v in r["margins"].items()))
            for p in r["phases"]:
                print(f"  {p['name']} • {p['distance']:.2f} {result['unit']} "
                      f"• rapide {p['rush_distance']:.2f} {result['unit']}")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
