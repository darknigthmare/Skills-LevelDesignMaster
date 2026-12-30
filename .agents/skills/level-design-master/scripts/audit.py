"""Audit d'un plan de niveau. Python 3.9+, sans dépendances. Voir references/audit.md."""
import argparse
import heapq
import itertools
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

LIMIT = 50000


def check(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        check(key not in result, f"Clé JSON répétée ({key})")
        result[key] = value
    return result


def fields(obj, required, extra, label):
    check(isinstance(obj, dict), f"{label} doit être un objet")
    missing = set(required.split()) - obj.keys()
    unexpected = obj.keys() - set((required + " " + extra).split())
    check(not missing, f"{label} • champs manquants {sorted(missing)}")
    check(not unexpected, f"{label} • champs inconnus {sorted(unexpected)}")


def number(x, label, positive=False):
    check(type(x) in (float, int) and math.isfinite(x) and x >= 0 and
          (not positive or x > 0), f"Nombre invalide pour {label} ({x})")
    return x


def named(x):
    return isinstance(x, str) and bool(x.strip())


def validate(plan):
    fields(plan, "name unit speed rush_speed start exit nodes edges main targets",
           "explore", "Plan")
    for key in ("name", "unit", "start", "exit"):
        check(named(plan[key]), f"Texte attendu pour {key}")
    speed = number(plan["speed"], "speed", True)
    check(number(plan["rush_speed"], "rush_speed", True) >= speed, "rush_speed < speed")
    t = plan["targets"]
    fields(t, "main_min_s main_max_s rush_min_s",
           "min_distance min_objective_gap max_objectives_per_zone max_quiet_s max_wait_s",
           "Cibles")
    for key, value in t.items():
        number(value, key, key not in {"max_wait_s", "rush_min_s"})
    check(t["rush_min_s"] <= t["main_max_s"] and t["main_min_s"] <= t["main_max_s"],
          "Bornes de durée incohérentes")
    check(type(t.get("max_objectives_per_zone", 1)) is int, "Quota de zone non entier")
    nodes = plan["nodes"]
    check(isinstance(nodes, dict) and plan["start"] in nodes and plan["exit"] in nodes
          and plan["start"] != plan["exit"], "Départ et sortie distincts requis dans nodes")
    for key, node in nodes.items():
        check(named(key), "Nom de lieu vide")
        fields(node, "zone", "beat objective", key)
        check(named(node["zone"]) and named(node.get("beat", "-")), f"Zone ou beat vide • {key}")
        check(type(node.get("objective", False)) is bool, f"objective doit être booléen • {key}")
    for route in ("main", "explore"):
        if route not in plan:
            continue
        path = plan[route]
        check(isinstance(path, list) and len(path) >= 2 and path[0] == plan["start"] and
              path[-1] == plan["exit"] and plan["exit"] not in path[:-1] and
              all(named(n) and n in nodes for n in path), f"Parcours invalide • {route}")
    edges = {}
    check(isinstance(plan["edges"], list) and plan["edges"], "Liste edges vide ou invalide")
    for i, e in enumerate(plan["edges"]):
        label = f"edges[{i}]"
        fields(e, "from to distance", "speed rush_speed play_s rush_play_s action wait_s needs optional", label)
        a, b = e["from"], e["to"]
        check(named(a) and named(b) and a in nodes and b in nodes and a != b and a != plan["exit"],
              f"Liaison invalide • {label}")
        check((a, b) not in edges, f"Liaison en double • {a} → {b}")
        needs = e.get("needs", [])
        check(isinstance(needs, list) and all(named(n) and n in nodes for n in needs),
              f"Prérequis inconnu • {label}")
        check(type(e.get("optional", False)) is bool, f"optional doit être booléen • {label}")
        v = number(e.get("speed", speed), label, True)
        check(number(e.get("rush_speed", plan["rush_speed"]), label, True) >= v,
              f"Vitesse rapide inférieure à la normale • {label}")
        d = number(e["distance"], label)
        number(e.get("wait_s", 0), label)
        active = number(e.get("play_s", 0), label)
        check((active == 0 or named(e.get("action"))) and
              number(e.get("rush_play_s", 0 if not active else None), label) <= active,
              f"Préciser action et rush_play_s entre 0 et play_s • {label}")
        check(math.isfinite(d / v + active), f"Durée hors limites • {label}")
        edges[a, b] = e
    return edges


def durations(plan, edge, fast):
    pace = "rush_speed" if fast else "speed"
    return (edge["distance"] / edge.get(pace, plan[pace]),
            edge.get("rush_play_s" if fast else "play_s", 0))


def progress_markers(edges, objectives):
    """Seules les premières validations changent l'état de progression du modèle."""
    return objectives | {n for edge in edges.values() for n in edge.get("needs", [])}


def search(plan, edges, objectives, report):
    """États (lieu, jalons validés). Chercher la fin la plus rapide et les états sans issue."""
    outgoing = defaultdict(list)
    tracked = progress_markers(edges, objectives)
    for (a, b), e in edges.items():
        outgoing[a].append((b, e))
    start = plan["start"]
    initial = (start, frozenset({start} & tracked))
    counter = itertools.count()
    queue = [(0, next(counter), initial)]
    costs = {initial: 0}
    parent = {initial: None}
    reverse = defaultdict(list)
    ends, reachable, usable = [], set(), set()
    bypassed = set()
    while queue:
        cost, _, state = heapq.heappop(queue)
        if cost > costs[state]:
            continue
        a, seen = state
        reachable.add(a)
        if a == plan["exit"]:
            ends.append(state)
            bypassed.update(objectives - seen)
            continue
        for b, e in outgoing[a]:
            if not seen.issuperset(e.get("needs", [])):
                continue
            usable.add((a, b))
            nxt = (b, seen | {b}) if b in tracked else (b, seen)
            reverse[nxt].append(state)
            candidate = cost + sum(durations(plan, e, True))
            check(math.isfinite(candidate), "Coût de parcours hors limites")
            if candidate < costs.get(nxt, math.inf):
                costs[nxt] = candidate
                parent[nxt] = state
                heapq.heappush(queue, (candidate, next(counter), nxt))
                check(len(costs) <= LIMIT, "Plus de 50 000 états. Découper par actes et tester les raccords.")
    missing = plan["nodes"].keys() - reachable
    if missing:
        report("UNREACHABLE", ", ".join(sorted(missing)))
    unused = edges.keys() - usable
    if unused:
        report("LOCKED_EDGE", ", ".join(f"{a} → {b}" for a, b in sorted(unused)))
    if not ends:
        report("NO_EXIT", "Aucune fin accessible depuis le départ")
        return None
    if bypassed:
        report("BYPASS", "Objectifs contournables • " + ", ".join(sorted(bypassed)))
    good = set(ends)
    stack = ends.copy()
    while stack:
        for prev in reverse[stack.pop()]:
            if prev not in good:
                stack.append(prev)
                good.add(prev)
    stuck = {a for a, seen in costs if (a, seen) not in good}
    if stuck:
        report("SOFTLOCK", "Au moins un état sans issue • " + ", ".join(sorted(stuck)))
    route = []
    step = ends[0]
    while step is not None:
        route.append(step[0])
        step = parent[step]
    return route[::-1]


def measure(plan, edges, key, path, report):
    fast = key == "rush"
    seen = {path[0]}
    travel = play = wait = length = quiet = longest = 0
    anchor = path[0]
    stretch = None
    objective = path[0] if plan["nodes"][path[0]].get("objective") else None
    gap = 0
    gaps, segments = [], []
    for a, b in zip(path, path[1:]):
        edge = edges.get((a, b))
        if edge is None or not seen.issuperset(edge.get("needs", [])):
            report("INVALID_ROUTE", f"{key} • liaison absente ou verrouillée • {a} → {b}")
            return None
        if key == "main" and edge.get("optional"):
            report("OPTIONAL_IN_MAIN", f"Activité facultative comptée • {a} → {b}")
        move, action = durations(plan, edge, fast)
        length += edge["distance"]
        gap += edge["distance"]
        travel += move
        play += action
        wait += edge.get("wait_s", 0)
        quiet += move
        if quiet > longest:
            longest, stretch = quiet, [anchor, b]
        node = plan["nodes"][b]
        if node.get("objective") and b not in seen:
            if objective is not None:
                gaps.append({"from": objective, "to": b, "distance": gap})
            objective, gap = b, 0
        if node.get("beat") or node.get("objective") or action:
            quiet, anchor = 0, b
        segments.append({"from": a, "to": b, "travel_s": move, "play_s": action,
                         "active_s": move + action, "at_s": travel + play})
        seen.add(b)
    check(math.isfinite(travel + play + wait) and math.isfinite(length), "Total hors limites")
    return dict(path=path, distance=length, travel_s=travel, play_s=play,
                active_s=travel + play, wait_s=wait, elapsed_s=travel + play + wait,
                longest_quiet_s=longest, stretch=stretch, gaps=gaps, segments=segments)


def repetitions(plan, edges, objectives, route):
    """Mesurer les passages supplémentaires à progression identique sur le parcours principal."""
    pending = progress_markers(edges, objectives)
    pending.discard(plan["start"])
    first, passages = {}, []
    kept_move = kept_play = kept_distance = 0
    move = play = distance = 0
    for i, segment in enumerate(route["segments"], 1):
        pair = segment["from"], segment["to"]
        length = edges[pair]["distance"]
        if pair in first and (length or segment["active_s"]):
            passages.append({"segment": i, "first_segment": first[pair],
                             "from": pair[0], "to": pair[1]})
            move += segment["travel_s"]
            play += segment["play_s"]
            distance += length
        else:
            first[pair] = i
            kept_move += segment["travel_s"]
            kept_play += segment["play_s"]
            kept_distance += length
        # Les validations sont permanentes. Dès qu'une nouvelle est acquise à
        # l'arrivée, l'état de départ précédent ne peut plus se reproduire.
        if pair[1] in pending:
            pending.remove(pair[1])
            first.clear()
    return dict(passages=passages, travel_s=move, play_s=play, active_s=move + play,
                distance=distance, remaining_active_s=kept_move + kept_play,
                remaining_distance=kept_distance)


def audit(plan):
    edges = validate(plan)
    issues, routes = [], {}
    t = plan["targets"]

    def report(code, detail):
        issues.append({"code": code, "detail": detail})

    objectives = {k for k, v in plan["nodes"].items() if v.get("objective")}
    zones = Counter(plan["nodes"][n]["zone"] for n in objectives)
    for zone, count in sorted(zones.items()):
        if count > t.get("max_objectives_per_zone", math.inf):
            report("CLUSTER", f"{zone} • {count} objectifs")
    fastest = search(plan, edges, objectives, report)
    for key, path in (("main", plan["main"]), ("rush", fastest), ("explore", plan.get("explore"))):
        if not path:
            continue
        data = measure(plan, edges, key, path, report)
        if not data:
            continue
        routes[key] = data
        sec = data["active_s"]
        if key == "main":
            repeat = data["repetition"] = repetitions(plan, edges, objectives, data)
            active, length = repeat["remaining_active_s"], repeat["remaining_distance"]
            qualifier = ""
            if repeat["passages"]:
                example = repeat["passages"][0]
                qualifier = " hors répétitions"
                report("REPEAT", f"{len(repeat['passages'])} passage(s) répété(s) sans nouveau jalon "
                       f"• {example['from']} → {example['to']} (segments {example['first_segment']} "
                       f"et {example['segment']}) • {repeat['active_s']:.1f} s actives et "
                       f"{repeat['distance']:g} {plan['unit']} • restent {active:.1f} s et "
                       f"{length:g} {plan['unit']}")
            if active < t["main_min_s"]:
                report("SHORT", f"Il manque {t['main_min_s'] - active:.1f} s de jeu principal{qualifier}")
            if sec > t["main_max_s"]:
                report("LONG", f"Dépassement de {sec - t['main_max_s']:.1f} s sur le parcours principal")
            if length < t.get("min_distance", 0):
                report("SMALL", f"Trajet de {length:g} {plan['unit']}{qualifier} sur {t['min_distance']:g} visés")
        if key == "rush" and sec < t["rush_min_s"]:
            report("RUSH", f"Fin possible en {sec:.1f} s actives sur {t['rush_min_s']:g} visées")
        if key in ("main", "rush"):
            for gap in data["gaps"]:
                if gap["distance"] < t.get("min_objective_gap", 0):
                    report("CLOSE", f"{key} • {gap['from']} → {gap['to']} • {gap['distance']:g} {plan['unit']}")
        if data["longest_quiet_s"] > t.get("max_quiet_s", math.inf):
            report("QUIET", f"{key} • {' → '.join(data['stretch'])} • {data['longest_quiet_s']:.1f} s de trajet sans événement déclaré")
        if data["wait_s"] > t.get("max_wait_s", math.inf):
            report("WAIT", f"{key} • {data['wait_s']:g} s passives")
    # Test de sensibilité, distinct du verdict et des relevés de jeu.
    sensitivity = None
    if "main" in routes:
        route = routes["main"]
        largest = max(route["segments"], key=lambda s: s["play_s"])
        fast_moves = sum(durations(plan, edges[s["from"], s["to"]], True)[0]
                         for s in route["segments"])
        sensitivity = {
            "margin_s": route["active_s"] - t["main_min_s"],
            "fast_travel_normal_actions_s": fast_moves + route["play_s"],
            "half_action_time_s": route["travel_s"] + route["play_s"] / 2,
            "largest_action": [largest["from"], largest["to"]] if largest["play_s"] else None,
            "without_largest_action_s": route["active_s"] - largest["play_s"],
        }
    return dict(name=plan["name"], unit=plan["unit"], routes=routes, issues=issues,
                sensitivity=sensitivity,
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
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(f"{result['name']} — estimation du plan")
        for key, r in result["routes"].items():
            print(f"{key} • {r['distance']:g} {result['unit']} • {r['active_s'] / 60:.2f} min actives "
                  f"({r['travel_s']:.1f} s de trajet + {r['play_s']:.1f} s d’action) • {r['wait_s']:g} s passives")
            print(" → ".join(r["path"]))
        risk = result["sensitivity"]
        if risk:
            print(f"Hypothèse • découverte à déplacement rapide • {risk['fast_travel_normal_actions_s']:.1f} s actives")
        if risk and risk["largest_action"]:
            print(f"Hypothèse • actions deux fois plus rapides • {risk['half_action_time_s']:.1f} s actives")
            print(f"Sans l’action la plus longue ({' → '.join(risk['largest_action'])}) • "
                  f"{risk['without_largest_action_s']:.1f} s actives")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
        if not result["issues"]:
            print("Plan dans les bornes déclarées. Vérifier en jeu.")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
