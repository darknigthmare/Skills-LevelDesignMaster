"""Vérifier allocations, encombrement et vagues d'un plan. Python 3.9+."""
import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from audit import check, fields, named, number, unique

KINDS = {"prop", "enemy", "ally", "resource"}


def vector(values, dim, label, size=False):
    check(isinstance(values, list) and len(values) == dim, f"Dimension invalide • {label}")
    for x in values:
        check(type(x) in (float, int) and math.isfinite(x) and (not size or x > 0),
              f"Coordonnée ou taille invalide • {label}")
    return values


def box(raw, dim, label):
    check(isinstance(raw, list) and len(raw) == 2, f"Boîte invalide • {label}")
    a, b = [vector(v, dim, label) for v in raw]
    check(all(x < y for x, y in zip(a, b)), f"Boîte vide ou inversée • {label}")
    return a, b


def footprint(at, size):
    bounds = [[p + sign * w / 2 for p, w in zip(at, size)] for sign in (-1, 1)]
    return box(bounds, len(size), "empreinte")


def contains(outer, inner):
    return all(a <= b and c <= d for a, b, c, d in zip(outer[0], inner[0], inner[1], outer[1]))


def intersection(a, b):
    return [min(y, v) - max(x, u) for x, y, u, v in zip(*a, *b)]


def overlap(a, b):
    return all(x > 0 for x in intersection(a, b))


def gap(a, b):
    return math.hypot(*(min(0, x) for x in intersection(a, b)))


def validate_catalog(catalog, dim):
    check(isinstance(catalog, dict) and catalog, "Catalogue vide")
    for key, f in catalog.items():
        fields(f, "kind size places", "near", key)
        check(named(key) and key not in KINDS and named(f["kind"]) and f["kind"] in KINDS,
              f"Famille ou rôle invalide • {key}")
        vector(f["size"], dim, key, True)
        places = f["places"]
        check(isinstance(places, list) and places and all(map(named, places)), f"Lieux invalides • {key}")
        if "near" in f:
            near = f["near"]
            fields(near, "family max_gap", "", key)
            check(named(near["family"]) and near["family"] in catalog, f"Ancrage inconnu • {key}")
            number(near["max_gap"], key)


def allocations(zone, catalog, counts, report):
    limits = zone["budgets"]
    check(isinstance(limits, dict) and limits, "Budgets de zone requis")
    for key, pair in limits.items():
        check(key in KINDS or key in catalog, f"Budget inconnu • {key}")
        check(isinstance(pair, list) and len(pair) == 2 and
              all(type(x) is int for x in pair) and 0 <= pair[0] <= pair[1], f"Budget invalide • {key}")
        if not pair[0] <= counts[key] <= pair[1]:
            report("BUDGET", f"{key} • {counts[key]} pour {pair[0]} à {pair[1]} prévus")
    for kind in sorted(KINDS):
        if counts[kind] and kind not in limits:
            report("NO_BUDGET", f"{kind} • {counts[kind]} sans budget déclaré")


def inspect_items(zone, catalog, dim, bounds, spawn, report):
    entries = zone["items"]
    check(isinstance(entries, dict), "items doit être un objet")
    counts, records, events = Counter(), {}, defaultdict(int)
    for name, item in entries.items():
        fields(item, "family at", "active", name)
        key = item["family"]
        check(named(name) and named(key) and key in catalog, f"Nom ou famille invalide • {name}")
        f = catalog[key]
        kind = f["kind"]
        counts.update([key, kind])
        shape = footprint(vector(item["at"], dim, name), f["size"])
        if zone["place"] not in f["places"]:
            report("CONTEXT", f"{name} • {key} incompatible avec {zone['place']}")
        if not contains(bounds, shape):
            report("OUTSIDE", name)
        start, end = 0, math.inf
        if "active" in item:
            active = item["active"]
            check(isinstance(active, list) and len(active) == 2, f"Intervalle requis • {name}")
            start, end = [number(t, name) for t in active]
            check(start < end, f"Intervalle vide ou inversé • {name}")
        if kind == "enemy":
            events[start] += 1
            events[end] -= 1
        if overlap(shape, spawn):
            report("SPAWN_BLOCKED", name)
        records[name] = (key, shape, start, end)

    # Balayage selon le premier axe. Les bords peuvent se toucher.
    candidates = {}
    for name in sorted(records, key=lambda n: records[n][1][0][0]):
        key, shape, start, end = records[name]
        candidates = {n: r for n, r in candidates.items() if r[1][1][0] > shape[0][0]}
        for other, (family, other_shape, left, right) in candidates.items():
            if left < end and start < right and overlap(shape, other_shape):
                code = "DUPLICATE" if key == family and shape == other_shape else "OVERLAP"
                report(code, f"{other} / {name}")
        candidates[name] = records[name]
        rule = catalog[key].get("near")
        if rule and not any(
            n != name and family == rule["family"] and left <= start and right >= end
            and gap(shape, other_shape) <= rule["max_gap"]
            for n, (family, other_shape, left, right) in records.items()
        ):
            report("ANCHOR", f"{name} • ancrage attendu près de {rule['family']}")
    active = peak = 0
    for t in sorted(events):
        active += events[t]
        peak = max(peak, active)
    allocations(zone, catalog, counts, report)
    return records, counts, peak


def inspect_routes(zone, dim, bounds, spawn, records, report):
    routes, forbidden = zone["routes"], zone.get("forbidden", {})
    check(isinstance(routes, dict) and isinstance(forbidden, dict), "routes et forbidden doivent être des objets")
    for key, raw in forbidden.items():
        area = box(raw, dim, key)
        check(named(key) and contains(bounds, area), f"Zone interdite invalide • {key}")
        for name, (_, shape, _, _) in records.items():
            if overlap(shape, area):
                report("FORBIDDEN", f"{name} • {key}")
    clear = Counter()
    retreats = []
    for key, rule in routes.items():
        fields(rule, "role boxes", "", key)
        role, raw = rule["role"], rule["boxes"]
        check(named(key) and role in ("exit", "retreat") and isinstance(raw, list) and raw,
              f"Trajet invalide • {key}")
        path = [box(b, dim, key) for b in raw]
        if (not contains(path[0], spawn) or not all(contains(bounds, b) for b in path)
                or any(w < need for a, b in zip(path, path[1:])
                       for w, need in zip(intersection(a, b), zone["body"]))):
            report("DISCONNECTED", key)
            continue
        blocked = [name for name, (_, shape, _, _) in records.items() if any(overlap(shape, b) for b in path)]
        if blocked:
            report("BLOCKED", f"{key} • {', '.join(blocked)}")
            continue
        if role == "retreat":
            if any(overlap(path[-1], end) for end in retreats) or overlap(path[-1], spawn):
                report("RETREAT_END", key)
                continue
            retreats.append(path[-1])
        clear[role] += 1
    if not clear["exit"]:
        report("NO_ACCESS", "Aucun accès libre déclaré depuis le départ")
    return clear["retreat"]


def inspect_zone(zone, catalog, dim, report):
    fields(zone, "place bounds spawn body budgets routes items", "forbidden combat", "Zone")
    check(named(zone["place"]), "Lieu requis")
    bounds = box(zone["bounds"], dim, "bounds")
    spawn = footprint(vector(zone["spawn"], dim, "spawn"), vector(zone["body"], dim, "body", True))
    check(contains(bounds, spawn), "Départ hors zone")
    records, counts, peak = inspect_items(zone, catalog, dim, bounds, spawn, report)
    retreats = inspect_routes(zone, dim, bounds, spawn, records, report)
    if "combat" in zone:
        combat = zone["combat"]
        fields(combat, "max_active safe_gap min_retreats", "", "Combat")
        for field in ("max_active", "min_retreats"):
            check(type(combat[field]) is int and combat[field] >= 0, f"Entier positif ou nul requis • {field}")
        safe = number(combat["safe_gap"], "safe_gap")
        for name, (key, shape, _, _) in records.items():
            if catalog[key]["kind"] == "enemy" and gap(shape, spawn) < safe:
                report("UNSAFE", f"{name} • distance de sécurité inférieure à {safe:g}")
        if peak > combat["max_active"]:
            report("WAVE", f"Pic de {peak} ennemis pour {combat['max_active']} autorisés")
        if retreats < combat["min_retreats"]:
            report("RETREAT", f"{retreats} replis libres pour {combat['min_retreats']} prévus")
    elif peak:
        report("NO_COMBAT_BUDGET", "Préciser les limites de rencontre")
    return {"counts": dict(counts), "peak_enemies": peak, "clear_retreats": retreats}


def audit(plan):
    fields(plan, "name unit dimensions catalog zones", "", "Plan")
    dim = plan["dimensions"]
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    check(type(dim) is int and dim in (2, 3), "Choisir 2 ou 3 dimensions")
    validate_catalog(plan["catalog"], dim)
    check(isinstance(plan["zones"], dict) and plan["zones"], "Au moins une zone requise")
    issues, summaries = [], {}
    for key, zone in plan["zones"].items():
        check(named(key), "Nom de zone vide")

        def report(code, detail):
            issues.append({"zone": key, "code": code, "detail": detail})

        summaries[key] = inspect_zone(zone, plan["catalog"], dim, report)
    return {"name": plan["name"], "zones": summaries, "issues": issues,
            "status": "review" if issues else "within_model"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique))
    except (OSError, ValueError, OverflowError, RecursionError) as err:
        print(f"Plan invalide • {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['name']} — vérification statique")
        for name, data in result["zones"].items():
            counts = ", ".join(f"{k}={data['counts'].get(k, 0)}" for k in sorted(KINDS))
            print(f"{name} • {counts} • pic ennemi {data['peak_enemies']} • replis libres {data['clear_retreats']}")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['zone']} • {issue['detail']}")
        if not result["issues"]:
            print("Plan dans les bornes déclarées. Vérifier en jeu.")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
