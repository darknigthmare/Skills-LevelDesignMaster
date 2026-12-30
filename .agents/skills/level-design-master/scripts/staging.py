"""Proposer une implantation compatible avec le plan de population d'une zone."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import population as pop
from audit import check, fields, named, number, unique


def prepare(plan):
    fields(plan, "name unit dimensions catalog zone quotas slots", "gaps variants seed max_states", "Implantation")
    dim, catalog, slots = plan["dimensions"], plan["catalog"], plan["slots"]
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    check(type(dim) is int and dim in (2, 3), "Choisir 2 ou 3 dimensions")
    pop.validate_catalog(catalog, dim)
    check(len(catalog) <= 32, "Découper le catalogue par zone, 32 familles maximum")
    check(isinstance(slots, dict) and 1 <= len(slots) <= 128 and all(map(named, slots)),
          "Prévoir de 1 à 128 emplacements nommés")
    check(type(plan.get("seed", 0)) is int, "La graine doit être entière")
    cap = plan.get("max_states", 25000)
    check(type(cap) is int and 1 <= cap <= 100000, "max_states hors de 1 à 100 000")
    quotas = plan["quotas"]
    kinds = {family["kind"] for family in catalog.values()}
    check(isinstance(quotas, dict) and kinds <= quotas.keys() <= kinds | catalog.keys(),
          "Indiquer les quotas de chaque rôle et éventuellement des familles connues")
    budgets = {}
    for key, q in quotas.items():
        check(isinstance(q, list) and len(q) == 3 and all(type(n) is int for n in q)
              and 0 <= q[0] <= q[1] <= q[2], f"Quota invalide • {key}")
        budgets[key] = [q[0], q[2]]
    variants = plan.get("variants", {})
    check(isinstance(variants, dict) and variants.keys() <= catalog.keys(), "Famille de variantes inconnue")
    for key, names in variants.items():
        check(isinstance(names, list) and names and all(map(named, names)) and len(set(names)) == len(names),
              f"Variantes vides ou répétées • {key}")
    gaps = {}
    check(isinstance(plan.get("gaps", []), list), "Liste gaps requise si renseignée")
    for g in plan.get("gaps", []):
        fields(g, "a b min", "", "Espacement")
        check(all(named(g[k]) and g[k] in catalog for k in ("a", "b")), "Famille d'espacement inconnue")
        pair = frozenset([g["a"], g["b"]])
        check(pair not in gaps, "Paire d'espacement répétée")
        gaps[pair] = number(g["min"], "écart")
    for name, slot in slots.items():
        fields(slot, "at accepts", "fixed exclusive yaw_deg", name)
        pop.vector(slot["at"], dim, name)
        options = slot["accepts"]
        check(isinstance(options, list) and options and all(named(f) and f in catalog for f in options)
              and len(set(options)) == len(options), f"Compatibilités invalides • {name}")
        check(slot.get("fixed", options[0]) in options and named(slot.get("exclusive", "-")),
              f"Affectation fixe ou conflit invalide • {name}")
        check(number(slot.get("yaw_deg", 0), name) < 360, f"Orientation hors de [0,360[ • {name}")
    fields(plan["zone"], "place bounds spawn body routes", "forbidden combat", "Zone")
    zone = dict(plan["zone"], items={}, budgets=budgets)
    check("enemy" not in kinds or "combat" in zone, "Préciser combat pour les ennemis")
    structural = []
    pop.inspect_zone(zone, catalog, dim,
                     lambda code, detail: structural.append((code, detail)) if code != "BUDGET" else None)
    return zone, gaps, structural


def candidates(plan, zone):
    spawn = pop.footprint(zone["spawn"], zone["body"])
    reserved = [("départ", spawn)] + list(zone.get("forbidden", {}).items())
    reserved.extend((name, b) for name, route in zone["routes"].items() for b in route["boxes"])
    options, rejected = {}, []
    for name, slot in plan["slots"].items():
        options[name] = []
        families = [slot["fixed"]] if "fixed" in slot else slot["accepts"]
        for key in families:
            f = plan["catalog"][key]
            shape = pop.footprint(slot["at"], f["size"])
            blocked = next((k for k, area in reserved if pop.overlap(shape, area)), None)
            if zone["place"] not in f["places"]:
                reason = "Usage incompatible avec le lieu"
            elif not pop.contains(zone["bounds"], shape):
                reason = "Empreinte hors limites"
            elif blocked is not None:
                reason = "Volume réservé • " + blocked
            elif f["kind"] == "enemy" and pop.gap(spawn, shape) < zone["combat"]["safe_gap"]:
                reason = "Ennemi trop proche du départ"
            else:
                options[name].append((key, shape))
                continue
            rejected.append(dict(slot=name, family=key, reason=reason))
    return options, rejected


def rotate(seq, seed):
    if not seq:
        return []
    i = seed % len(seq)
    return seq[i:] + seq[:i]


def search(plan, zone, options, gaps):
    """Séparer les limites obligatoires de l'écart aux cibles, puis minimiser cet écart."""
    slots, catalog, quotas = plan["slots"], plan["catalog"], plan["quotas"]
    seed, cap = plan.get("seed", 0), plan.get("max_states", 25000)
    order = rotate(sorted(slots), seed)
    order.sort(key=lambda k: ("fixed" not in slots[k], len(options[k])))
    keys = {k: (k, f["kind"]) if k in quotas else (f["kind"],) for k, f in catalog.items()}
    remaining = [Counter() for _ in range(len(order)+1)]
    for i in reversed(range(len(order))):
        available = {q for family, _ in options[order[i]] for q in keys[family]}
        remaining[i] = remaining[i+1].copy()
        remaining[i].update(available)
    visited, cut, best, score = 0, False, None, None
    placed, counts, exclusive = {}, Counter(), set()
    rejects = Counter()

    def fits(name, family, shape):
        if slots[name].get("exclusive") in exclusive:
            return False
        for other, box in placed.values():
            if pop.overlap(shape, box) or pop.gap(shape, box) < gaps.get(frozenset((family, other)), 0):
                return False
        return True

    def visit(i):
        nonlocal visited, cut, best, score
        if cut or score == 0:
            return
        if visited >= cap:
            cut = True
            return
        visited += 1
        lower = 0
        for q, (minimum, target, maximum) in quotas.items():
            n = counts[q]
            possible = n + remaining[i][q]
            if n > maximum or possible < minimum:
                rejects[f"quota • {q}"] += 1
                return
            lower += max(0, n-target, target-possible)
        if score is not None and lower >= score:
            return
        if i == len(order):
            for name, (family, shape) in placed.items():
                rule = catalog[family].get("near")
                if rule and not any(other != name and key == rule["family"]
                                    and pop.gap(shape, box) <= rule["max_gap"]
                                    for other, (key, box) in placed.items()):
                    rejects[f"ancrage • {family}"] += 1
                    return
            best, score = placed.copy(), lower
            return
        name = order[i]
        group = slots[name].get("exclusive")
        choices = rotate(sorted(options[name]), seed)
        if "fixed" not in slots[name]:
            choices.append((None, None))
        # Une place vide reste préférable à un doublon sans fonction.
        choices.sort(key=lambda pair: sum(1 if counts[q] >= quotas[q][1] else -1
                                           for q in keys.get(pair[0], ())))
        for family, shape in choices:
            if cut or score == 0:
                return
            if family is None:
                visit(i+1)
                continue
            if not fits(name, family, shape):
                rejects[f"conflit • {name}"] += 1
                continue
            if catalog[family]["kind"] == "enemy" and counts["enemy"] >= zone["combat"]["max_active"]:
                rejects["pic d’ennemis"] += 1
                continue
            placed[name] = (family, shape)
            counts.update(keys[family])
            if group:
                exclusive.add(group)
            visit(i+1)
            if group:
                exclusive.remove(group)
            counts.subtract(keys[family])
            del placed[name]

    visit(0)
    return best, score, visited, cut, dict(rejects)


def audit(plan):
    zone, gaps, structural = prepare(plan)
    issues = [dict(code=code, detail=detail) for code, detail in structural]
    options, rejected = candidates(plan, zone)
    result = dict(name=plan["name"], status="review", issues=issues, excluded=rejected,
                  complete=False, states=0, deviation=None, counts=None, items=None, appearance=None,
                  conflicts={}, population=None)
    if structural:
        return result
    best, score, visited, cut, conflicts = search(plan, zone, options, gaps)
    result.update(states=visited, complete=not cut, deviation=score, conflicts=conflicts)
    if cut:
        issues.append(dict(code="SEARCH_LIMIT", detail=f"{visited} états • optimalité inconnue"))
    if best is None:
        if not cut:
            issues.append(dict(code="NO_LAYOUT", detail="Aucune implantation ne satisfait toutes les contraintes"))
        return result
    counts, appearance = Counter(), {}
    for name in sorted(best):
        key = best[name][0]
        slot = plan["slots"][name]
        zone["items"][name] = dict(family=key, at=slot["at"])
        variants = plan.get("variants", {}).get(key, [key])
        variant = variants[(plan.get("seed", 0) + counts[key]) % len(variants)]
        appearance[name] = dict(variant=variant, yaw_deg=slot.get("yaw_deg", 0))
        counts.update((key, plan["catalog"][key]["kind"]))
    output = dict(name=plan["name"], unit=plan["unit"], dimensions=plan["dimensions"],
                  catalog=plan["catalog"], zones={plan["name"]: zone})
    issues.extend(pop.audit(output)["issues"])
    return dict(result, items=zone["items"], appearance=appearance, population=output,
                counts={k: counts[k] for k in sorted(plan["catalog"].keys() | plan["quotas"].keys())},
                status="review" if issues else "within_model")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        p = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(p)
    except (OSError, ValueError, ArithmeticError, RecursionError) as err:
        print(f"Implantation invalide • {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        print(f"{result['name']} • {result['states']} états")
        if result["items"] is not None:
            print(f"Écart cumulé aux cibles • {result['deviation']}")
            for name, item in result["items"].items():
                style = result["appearance"][name]
                print(f"{name} • {item['family']} • {item['at']} • {style['variant']} • {style['yaw_deg']}°")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
