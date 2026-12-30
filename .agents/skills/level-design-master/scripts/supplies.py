"""Vérifier et dimensionner les prises avant chaque obstacle. Voir references/ressources.md."""
import argparse
import json
import sys
from pathlib import Path

from audit import check, fields, named, unique

COUNTS = "cost pickups optional missed slots waste recover"


def validate(plan):
    fields(plan, "name resources stages", "", "Plan")
    resources = plan["resources"]
    check(named(plan["name"]) and isinstance(resources, dict) and resources, "Nom et ressources requis")
    for key, r in resources.items():
        check(named(key), "Ressource sans nom")
        fields(r, "initial capacity per_pickup", "", key)
        check(all(type(n) is int and n >= 0 for n in r.values()) and r["initial"] <= r["capacity"]
              and r["capacity"] and r["per_pickup"], f"Stock, capacité ou rendement invalide • {key}")
    check(isinstance(plan["stages"], list) and plan["stages"], "Étapes manquantes")
    seen = set()
    for i, stage in enumerate(plan["stages"]):
        fields(stage, "name cost", COUNTS + " refill", f"stages[{i}]")
        name = stage["name"]
        check(named(name) and name not in seen, f"Nom d’étape vide ou répété • {i}")
        seen.add(name)
        for key in COUNTS.split():
            table = stage.get(key, {})
            check(isinstance(table, dict) and table.keys() <= resources.keys()
                  and all(type(n) is int and n >= 0 for n in table.values()), f"{name} • {key} invalide")
        for key, n in stage.get("missed", {}).items():
            check(n <= stage.get("pickups", {}).get(key, 0), f"{name} • prises manquées impossibles")
        refill = stage.get("refill", [])
        check(isinstance(refill, list) and all(named(k) and k in resources for k in refill)
              and len(set(refill)) == len(refill) and not set(refill).intersection(stage.get("recover", {})),
              f"{name} • recharge inconnue, répétée ou cumulée avec recover")


def scenario(stages, key, variant):
    rows = []
    for stage in stages:
        q = {field: stage.get(field, {}).get(key, 0) for field in COUNTS.split()}
        pickups, cost = q["pickups"], q["cost"]
        if variant == "rich":
            pickups += q["optional"]
        if variant == "poor":
            pickups -= q["missed"]
            cost += q["waste"]
        rows.append(dict(stage=stage["name"], pickups=pickups, cost=cost, slots=q["slots"],
                         recover=q["recover"], refill=key in stage.get("refill", [])))
    return rows


def requirements(rows, size, extras):
    """Stock minimal avant chaque coût, en supposant les prises futures disponibles."""
    reserve = 0
    targets = []
    for row, count in zip(reversed(rows), reversed(extras)):
        required = row["cost"] + reserve
        targets.append(required)
        supply = row["recover"] + (row["pickups"] + count) * size
        reserve = 0 if row["refill"] else max(0, required - supply)
    return targets[::-1]


def simulate(rows, resource, mode):
    stock, cap, size = (resource[k] for k in ("initial", "capacity", "per_pickup"))
    slots = [row["slots"] for row in rows]
    targets = requirements(rows, size, slots) if mode == "minimum" else None
    steps, extras = [], []
    for i, row in enumerate(rows):
        recovered = cap - stock if row["refill"] else row["recover"]
        offered = stock + recovered + row["pickups"] * size
        extra = 0
        if mode == "minimum":
            # Attendre le dernier site utile. Ne jamais dépasser le nombre d'emplacements.
            extra = min(slots[i], (max(0, targets[i] - offered) + size - 1) // size)
        elif mode == "maximum":
            extra = min(slots[i], (max(0, cap - offered) + size - 1) // size)
        extras.append(extra)
        offered += extra * size
        before = min(cap, offered)
        after = before - row["cost"]
        steps.append(dict(index=i + 1, stage=row["stage"], incoming=stock, recovered=recovered,
                          pickups=row["pickups"], extra=extra, overflow=offered - before,
                          before=before, cost=row["cost"], after=after if after >= 0 else None,
                          shortage=max(0, -after)))
        if after < 0:
            return steps, steps[-1]
        stock = after
    # Dépense supplémentaire possible à une seule étape, toutes les autres inchangées.
    for step, target in zip(steps, requirements(rows, size, extras)):
        step["tolerance"] = step["before"] - target
    return steps, None


def analyze(rows, resource):
    steps, failure = simulate(rows, resource, "current")
    result = dict(steps=steps, first_break=failure, minimum_extra=0, placements=[],
                  corrected_steps=None, blocked=None)
    if not failure:
        return result
    _, blocked = simulate(rows, resource, "maximum")
    if blocked:
        result.update(minimum_extra=None, blocked=blocked)
        return result
    fixed, error = simulate(rows, resource, "minimum")
    check(error is None, "Répartition incohérente avec les emplacements")
    result["corrected_steps"] = fixed
    result["minimum_extra"] = sum(step["extra"] for step in fixed)
    result["placements"] = [dict(stage=s["stage"], count=s["extra"]) for s in fixed if s["extra"]]
    return result


def audit(plan):
    validate(plan)
    routes, issues = {}, []
    for variant in ("main", "rich", "poor"):
        data = {k: analyze(scenario(plan["stages"], k, variant), r) for k, r in plan["resources"].items()}
        failures = [r["first_break"] for r in data.values() if r["first_break"]]
        first = min((f["index"] for f in failures), default=None)
        counts = [r["minimum_extra"] for r in data.values()]
        routes[variant] = dict(resources=data, minimum_extra=None if None in counts else sum(counts),
                               first_break=plan["stages"][first - 1]["name"] if first else None)

    def report(code, detail):
        issues.append(dict(code=code, detail=detail))

    for key, resource in plan["resources"].items():
        main, rich, poor = (routes[v]["resources"][key] for v in ("main", "rich", "poor"))
        failure = main["first_break"] or poor["first_break"]
        if not failure:
            continue
        if not main["first_break"]:
            code, reason = "FRAGILE", "variante pauvre"
        elif not rich["first_break"]:
            code, reason = "OPTIONAL_DEPENDENCY", "dépend du détour facultatif"
        else:
            code, reason = "SHORTAGE", "parcours principal et détour insuffisants"
        report(code, f"{key} • {reason} • {failure['stage']} • manque {failure['shortage']}")
        blocked = poor["blocked"]
        if blocked:
            reason = "CAPACITY" if blocked["cost"] > resource["capacity"] else "NO_PLACEMENT"
            report(reason, f"{key} • variante pauvre • {blocked['stage']} • "
                   f"{blocked['before']}/{blocked['cost']} même avec tous les emplacements")
    return dict(name=plan["name"], routes=routes, issues=issues,
                status="review" if issues else "within_model")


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
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["name"])
        for variant, data in result["routes"].items():
            print(f"{variant} • première rupture • {data['first_break'] or 'aucune'}")
            if data["minimum_extra"] is not None:
                print(f"  Minimum de prises supplémentaires • {data['minimum_extra']}")
            for key, row in data["resources"].items():
                stocks = " → ".join(str(s["before"]) for s in row["steps"])
                print(f"  {key} • stocks avant les obstacles • {stocks}")
                if row["blocked"]:
                    print("    Aucun placement suffisant avec ces contraintes")
                for place in row["placements"]:
                    print(f"    +{place['count']} prise(s) avant {place['stage']}")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
