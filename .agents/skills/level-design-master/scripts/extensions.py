"""Comparer des extensions jouables d'un plan en conservant ses cibles et ses raccourcis."""

from collections import Counter
from itertools import product

import audit as graph
from audit import check, fields, named, number
from design_cli import finish, integer, run


def prepare(spec):
    fields(spec, "name base budget options", "min_half_s", "Extensions")
    check(named(spec["name"]), "Nom requis")
    edges = graph.validate(spec["base"])
    check(len(edges) <= 500, "Découper le projet par mission")
    integer(spec["budget"], "budget")
    number(spec.get("min_half_s", 0), "min_half_s")
    options = spec["options"]
    check(isinstance(options, dict) and 1 <= len(options) <= 64, "De 1 à 64 options")
    ids = set(spec["base"]["nodes"])
    groups, size = {}, 1
    for name, option in options.items():
        check(named(name), "Option sans nom")
        fields(option, "edge cost steps", "", name)
        integer(option["cost"], "cost", 1)
        pair = option["edge"]
        check(isinstance(pair, list) and len(pair) == 2 and all(map(named, pair)) and
              tuple(pair) in edges, f"Liaison inconnue • {name}")
        edge = edges[tuple(pair)]
        check(not edge.get("optional"), "Ne pas compter un détour facultatif")
        steps = option["steps"]
        check(isinstance(steps, list) and 1 <= len(steps) <= 20, "De 1 à 20 étapes par option")
        for step in steps:
            fields(step, "id zone choice effect distance play_s rush_play_s", "", name)
            check(all(named(step[k]) for k in ("id", "zone", "choice", "effect")) and step["id"] not in ids,
                  "Identifiant inédit, lieu, décision et conséquence requis")
            ids.add(step["id"])
            number(step["distance"], "distance", True)
            check(number(step["rush_play_s"], "rush_play_s") <= number(step["play_s"], "play_s", True),
                  "Action rapide plus longue que l’action en découverte")
        groups.setdefault(tuple(pair), [None]).append(name)
    for choices in groups.values():
        size *= len(choices)
    check(size <= 4096 and size * (len(edges) + len(ids)) <= 300000,
          "Trop de combinaisons. Isoler quelques secteurs voisins")
    return list(groups.values())


def expand(spec, selected):
    base = spec["base"]
    replacements = {tuple(spec["options"][k]["edge"]): spec["options"][k]["steps"] for k in selected}
    nodes, edges = dict(base["nodes"]), []
    for edge in base["edges"]:
        start, end = edge["from"], edge["to"]
        for step in replacements.get((start, end), []):
            key = step["id"]
            nodes[key] = dict(zone=step["zone"], beat=step["effect"])
            # Garder le prérequis à l'entrée de la nouvelle séquence et sur la liaison d'origine.
            leg = {k: edge[k] for k in ("speed", "rush_speed", "needs") if k in edge}
            leg.update({k: step[k] for k in ("distance", "play_s", "rush_play_s")})
            leg.update({"from": start, "to": key, "action": step["choice"]})
            edges.append(leg)
            start = key
        edges.append({**edge, "from": start})
    new = dict(base, nodes=nodes, edges=edges)
    for key in ("main", "explore"):
        if key not in base:
            continue
        path = base[key]
        route = [path[0]]
        for a, b in zip(path, path[1:]):
            route.extend(s["id"] for s in replacements.get((a, b), []))
            route.append(b)
        new[key] = route
    return new


def measure(plan, floor):
    report = graph.audit(plan)
    main = report["routes"].get("main", {})
    rush = report["routes"].get("rush", {})
    half = (report["sensitivity"] or {}).get("half_action_time_s")
    issues = report["issues"]
    if half is not None and half < floor:
        issues.append(dict(code="HALF_SHORT", detail=f"Actions écourtées • {half:g} s sur {floor:g} s"))
    return dict(main_s=main.get("active_s"), rush_s=rush.get("active_s"), half_s=half,
                distance=main.get("distance"), issues=issues)


def audit(spec):
    groups = prepare(spec)
    floor = spec.get("min_half_s", 0)
    prior = measure(spec["base"], floor)
    trials, passed, best = 0, 0, None
    blocked, reasons = [], Counter()
    for picked in product(*groups):
        selected = sorted(k for k in picked if k is not None)
        cost = sum(spec["options"][k]["cost"] for k in selected)
        trials += 1
        candidate = expand(spec, selected)
        result = measure(candidate, floor) if selected else prior
        if result["issues"]:
            reasons.update({i["code"] for i in result["issues"]})
            continue
        passed += 1
        score = (cost, len(selected), -result["half_s"], selected)
        if best is None or score < best[0]:
            best = (score, result, candidate)
    proposal = None
    if best is None:
        blocked.append(dict(code="NO_EXTENSION", detail="Aucune combinaison ne satisfait toutes les cibles du plan"))
    else:
        (cost, _, _, chosen), result, candidate = best
        if cost > spec["budget"]:
            blocked.append(dict(code="EXTENSION_COST", detail=f"Coût minimal de {cost} pour {spec['budget']} disponibles"))
        proposal = dict(cost=cost, chosen=chosen, after=result, plan=candidate)
    return finish(spec["name"], blocked, before=prior, tested=trials, feasible=passed,
                  budget=spec["budget"], rejected_by=dict(sorted(reasons.items())),
                  unit=spec["base"]["unit"], proposal=proposal)


def render(r):
    text = f"{r['feasible']} combinaisons conformes sur {r['tested']} étudiées"
    p = r["proposal"]
    if p:
        a = p["after"]
        text += ("\nSélection • " + (", ".join(p["chosen"]) or "conserver le plan actuel") +
                 f" • coût {p['cost']} sur {r['budget']}\nDécouverte {a['main_s']:g} s • "
                 f"direct {a['rush_s']:g} s • actions écourtées {a['half_s']:g} s")
    return text


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
