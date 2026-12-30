"""Vérifier l’équité de chaque départ sur des liaisons chronométrées. Python 3.9+."""

import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path

from audit import check, fields, named, unique
from world import ms, shortest


def names(items, valid=None, empty=False):
    return (isinstance(items, list) and (empty or len(items) > 0) and
            all(named(k) and (valid is None or k in valid) for k in items) and
            len(items) == len(set(items)))


def time(value):
    duration = ms(value)
    check(duration <= 10**12, "Durée hors limites")
    return duration


def validate(plan):
    fields(plan, "name nodes links spawns goals min_exits min_safe_s", "", "Départs")
    check(named(plan["name"]) and names(plan["nodes"]), "Nom et liste de lieux distincts requis")
    nodes = set(plan["nodes"])
    spawns, goals, links = plan["spawns"], plan["goals"], plan["links"]
    for table in (spawns, goals):
        check(isinstance(table, dict) and table and all(map(named, table)), "Table nommée attendue")
    check(isinstance(links, list) and links, "Liaisons requises")
    check(len(spawns) <= 128 and len(goals) <= 64 and
          (len(links) + len(nodes)) * len(spawns) * (len(goals)+1) <= 2_000_000,
          "Lot trop grand. Découper par manche ou par secteur")
    check(type(plan["min_exits"]) is int and 1 <= plan["min_exits"] <= 16,
          "min_exits doit être un entier de 1 à 16")
    time(plan["min_safe_s"])
    for k, s in spawns.items():
        fields(s, "node team profile local exits fire_from", "ready_s fire_s protection_s", k)
        check(named(s["team"]) and named(s["profile"]) and named(s["node"]) and s["node"] in nodes,
              f"Départ, équipe ou profil incorrect • {k}")
        check(names(s["local"], nodes, True) and names(s["exits"], nodes)
              and names(s["fire_from"], nodes, True), f"Lieux inconnus ou dupliqués • {k}")
        check(s["node"] not in s["local"] + s["exits"] and not set(s["local"]).intersection(s["exits"]),
              f"Séparer départ, secteur local et issues • {k}")
        for key in ("ready_s", "fire_s", "protection_s"):
            time(s.get(key, 0))
    check(len({s["team"] for s in spawns.values()}) >= 2, "Deux équipes au minimum")
    for k, goal in goals.items():
        fields(goal, "kind sites max_s max_gap_s", "min_s", k)
        check(goal["kind"] in ("objective", "resource") and names(goal["sites"], nodes),
              f"Nature ou lieux de l’enjeu invalides • {k}")
        time(goal["max_gap_s"])
        check(time(goal.get("min_s", 0)) <= time(goal["max_s"]), f"Bornes inversées • {k}")
    profiles = {s["profile"] for s in spawns.values()}
    networks = {p: {k: {} for k in nodes} for p in profiles}
    for i, link in enumerate(links):
        label = f"links[{i}]"
        fields(link, "from to s", "both", label)
        a, b = link["from"], link["to"]
        check(named(a) and named(b) and a in nodes and b in nodes and a != b
              and type(link.get("both", False)) is bool, f"Liaison invalide • {label}")
        costs = link["s"]
        if not isinstance(costs, dict):
            costs = dict.fromkeys(profiles, costs)
        check(costs and costs.keys() <= profiles, f"Profils non joués ou manquants • {label}")
        for profile, value in costs.items():
            graph = networks[profile]
            duration = time(value)
            check(duration > 0, f"Temps de liaison nul • {label}")
            for u, v in ([(a, b), (b, a)] if link.get("both") else [(a, b)]):
                check(v not in graph[u], f"Liaison dupliquée • {profile} • {u} → {v}")
                graph[u][v] = duration
    return networks


def reconstruct(parent, end):
    path = [end]
    while path[-1] in parent:
        path.append(parent[path[-1]])
    return path[::-1]


def escapes(graph, spawn, limit):
    """Flot unitaire par lieu, arrêté dès que le quota d’issues est atteint."""
    start, boundary = spawn["node"], set(spawn["exits"])
    zone = set(spawn["local"]) | boundary
    source, sink = (start, 1), (None, 0)
    residual = defaultdict(dict)

    def edge(a, b):
        residual[a][b], residual[b][a] = True, False

    for n in zone:
        edge((n, 0), (n, 1))
        if n in boundary:
            edge((n, 1), sink)
    for n in [start] + spawn["local"]:
        for target in graph[n]:
            if target in zone:
                edge((n, 1), (target, 0))
    for _ in range(limit):
        queue, visited, parent = deque([source]), {source}, {}
        while queue and sink not in visited:
            n = queue.popleft()
            for v, free in residual[n].items():
                if free and v not in visited:
                    queue.append(v)
                    visited.add(v)
                    parent[v] = n
        if sink not in visited:
            break
        v = sink
        while v != source:
            u = parent[v]
            residual[u][v], residual[v][u] = False, True
            v = u
    routes = []
    for (first, side), free in residual[source].items():
        if not free:
            path = [start, first]
            while path[-1] not in boundary:
                path.append(next(target for (target, side), capacity in residual[(path[-1], 1)].items()
                                 if not capacity and target != path[-1]))
            duration = sum(graph[a][b] for a, b in zip(path, path[1:]))
            routes.append(dict(path=path, travel_s=duration/1000))
    return routes


def danger(spawn, spawns, distances):
    """Première occasion adverse depuis un poste de tir déclaré."""
    best = None
    for other, rival in spawns.items():
        if rival["team"] == spawn["team"]:
            continue
        dist, parent = distances[other]
        for post in spawn["fire_from"]:
            if post in dist:
                arrival = time(rival.get("ready_s", 0)) + dist[post] + time(rival.get("fire_s", 0))
                best = min(best, (arrival, other, post)) if best else (arrival, other, post)
    if not best:
        return None
    arrival, other, post = best
    raw = max(0, arrival-time(spawn.get("ready_s", 0)))
    effective = max(raw, time(spawn.get("protection_s", 0)))
    return dict(rival=other, post=post, path=reconstruct(distances[other][1], post),
                exposed_s=raw/1000, vulnerable_s=effective/1000)


def audit(plan):
    graphs = validate(plan)
    spawns = plan["spawns"]
    distances = {k: shortest(graphs[s["profile"]], [s["node"]]) for k, s in spawns.items()}
    issues, starts, goals = [], {}, {}

    def report(code, detail):
        issues.append(dict(code=code, detail=detail))

    for k, s in spawns.items():
        routes = escapes(graphs[s["profile"]], s, plan["min_exits"])
        if len(routes) < plan["min_exits"]:
            report("BOTTLENECK", f"{k} • {len(routes)} issues indépendantes sur {plan['min_exits']} demandées")
        risk = danger(s, spawns, distances)
        if risk and risk["vulnerable_s"] < plan["min_safe_s"]:
            report("EARLY_HIT", f"{k} • {risk['rival']} depuis {risk['post']} "
                   f"à {risk['vulnerable_s']:g} s pour {plan['min_safe_s']} s de sécurité visées")
        starts[k] = dict(team=s["team"], profile=s["profile"], escapes=routes, danger=risk, arrivals={})

    for name, goal in plan["goals"].items():
        arrivals = {}
        for k, s in spawns.items():
            dist, parent = distances[k]
            choices = [(dist[n], n) for n in goal["sites"] if n in dist]
            starts[k]["arrivals"][name] = None
            if not choices:
                report("NO_ACCESS", f"{k} • {name} inaccessible pour {s['profile']}")
                continue
            travel, site = min(choices)
            arrival = arrivals[k] = travel + time(s.get("ready_s", 0))
            starts[k]["arrivals"][name] = dict(site=site, travel_s=travel/1000, at_s=arrival/1000,
                                               path=reconstruct(parent, site))
            if arrival > time(goal["max_s"]):
                report("LATE_ACCESS", f"{k} • {name} à {arrival/1000:g} s après la limite de {goal['max_s']} s")
            if arrival < time(goal.get("min_s", 0)):
                report("EARLY_ACCESS", f"{k} • {name} à {arrival/1000:g} s avant le minimum de {goal['min_s']} s")

        def split(by):
            groups = {}
            for k, s in spawns.items():
                group = groups.setdefault(s[by], dict(times_s=[], missing=[]))
                if k in arrivals:
                    group["times_s"].append(arrivals[k]/1000)
                else:
                    group["missing"].append(k)
            return groups

        fast = min(arrivals, key=arrivals.get) if arrivals else None
        slow = max(arrivals, key=arrivals.get) if arrivals else None
        gap = arrivals[slow] - arrivals[fast] if len(arrivals) >= 2 else None
        if gap is not None and gap > time(goal["max_gap_s"]):
            report("START_GAP", f"{name} • {gap/1000:g} s entre {fast} et {slow} "
                   f"pour {goal['max_gap_s']} s admises")
        goals[name] = dict(kind=goal["kind"], fastest=fast, slowest=slow,
                           gap_s=None if gap is None else gap/1000, teams=split("team"),
                           profiles=split("profile"), complete=len(arrivals) == len(spawns))
    return dict(name=plan["name"], status="review" if issues else "within_model", issues=issues,
                spawns=starts, goals=goals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(plan)
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"Entrée invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['name']} • {result['status']}")
        for k, goal in result["goals"].items():
            gap = "inconnu" if goal["gap_s"] is None else f"{goal['gap_s']:g} s"
            print(f"{k} • écart entre départs accessibles • {gap}")
        for k, s in result["spawns"].items():
            hit = "non observée" if not s["danger"] else f"{s['danger']['vulnerable_s']:g} s"
            print(f"{k} • {len(s['escapes'])} chemins témoins • première menace déclarée • {hit}")
        for issue in result["issues"]:
            print(f"{issue['code']} • {issue['detail']}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
