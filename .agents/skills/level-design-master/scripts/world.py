"""Auditer les activités d'un monde ouvert sur un réseau de temps joués. Python 3.9+."""
import argparse
import heapq
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

from audit import check, fields, named, number, unique


def ms(value):
    """Les bornes d'intervalles doivent coïncider malgré les décimales du JSON."""
    n = Decimal(str(number(value, "Durée"))) * 1000
    check(n == int(n), f"Durée plus précise que la milliseconde • {value}")
    return int(n)


def count(value, label):
    check(type(value) is int and value >= 0, f"Entier positif ou nul attendu • {label}")


def network(plan):
    fields(plan, "name roles nodes links origins", "routes", "Monde")
    check(named(plan["name"]), "Nom de monde requis")
    for k in ("roles", "nodes", "origins", "routes"):
        table = plan.get(k, {})
        check(isinstance(table, dict) and (table or k == "routes") and all(map(named, table)),
              f"Table absente, vide ou invalide • {k}")
    nodes, roles = plan["nodes"], plan["roles"]
    for key, r in roles.items():
        fields(r, "reach_s min_sites max_sites min_kinds", "refuge_s", key)
        for k in ("min_sites", "max_sites", "min_kinds"):
            count(r[k], key + "." + k)
        check(max(r["min_sites"], r["min_kinds"]) <= r["max_sites"], f"Seuils incompatibles • {key}")
        ms(r["reach_s"])
        if "refuge_s" in r:
            ms(r["refuge_s"])
    for key, n in nodes.items():
        fields(n, "zone role", "activity refuge", key)
        check(named(n["zone"]) and named(n["role"]) and n["role"] in roles, f"Zone ou rôle invalide • {key}")
        check(named(n.get("activity", "-")) and type(n.get("refuge", False)) is bool,
              f"Activité ou refuge invalide • {key}")
    for key, target in plan["origins"].items():
        fields(target, "trip_s min_trips", "", key)
        check(key in nodes, f"Origine inconnue • {key}")
        ms(target["trip_s"])
        count(target["min_trips"], key)
    graph = {k: {} for k in nodes}
    reverse = {k: {} for k in nodes}
    check(isinstance(plan["links"], list) and plan["links"], "Liaisons requises")
    for i, link in enumerate(plan["links"]):
        label = f"links[{i}]"
        fields(link, "from to s role", "both", label)
        a, b = link["from"], link["to"]
        check(named(a) and named(b) and a in nodes and b in nodes and a != b,
              f"Extrémités invalides • {label}")
        check(named(link["role"]) and link["role"] in roles and type(link.get("both", False)) is bool,
              f"Rôle ou direction invalide • {label}")
        length = ms(link["s"])
        check(length > 0, f"Temps de liaison nul • {label}")
        for u, v in ([(a, b), (b, a)] if link.get("both") else [(a, b)]):
            check(v not in graph[u], f"Liaison dupliquée • {u} → {v}")
            graph[u][v] = reverse[v][u] = length
    for key, route in plan.get("routes", {}).items():
        fields(route, "path max_gap_s", "min_gap_s min_fastest_s", key)
        path = route["path"]
        check(isinstance(path, list) and len(path) >= 2 and all(named(n) and n in nodes for n in path)
              and all(b in graph[a] for a, b in zip(path, path[1:])), f"Parcours irréalisable • {key}")
        check(ms(route.get("min_gap_s", 0)) <= ms(route["max_gap_s"]), f"Intervalles inversés • {key}")
        if "min_fastest_s" in route:
            ms(route["min_fastest_s"])
            check(path[0] != path[-1], f"Seuil de raccourci sur boucle • {key}")
    return graph, reverse


def shortest(graph, starts, limit=None):
    """Dijkstra multi-source. Les poids sont strictement positifs."""
    dist = {n: 0 for n in starts}
    prev = {}
    queue = [(0, n) for n in dist]
    heapq.heapify(queue)
    while queue:
        elapsed, n = heapq.heappop(queue)
        if elapsed != dist[n]:
            continue
        for other, duration in graph[n].items():
            arrival = elapsed + duration
            if (limit is None or arrival <= limit) and (other not in dist or arrival < dist[other]):
                dist[other], prev[other] = arrival, n
                heapq.heappush(queue, (arrival, other))
    return dist, prev


def departures(plan, graph, reverse, sites, report):
    origins, reached = {}, set()
    for start, target in plan["origins"].items():
        out, _ = shortest(graph, [start])
        back, _ = shortest(reverse, [start])
        reached.update(out)
        trips, no_return, distant, unreachable = {}, [], {}, []
        for n in sites:
            if n == start:
                continue
            if n not in out:
                unreachable.append(n)
            elif n not in back:
                no_return.append(n)
            else:
                cost = out[n] + back[n]
                table = trips if cost <= ms(target["trip_s"]) else distant
                table[n] = cost / 1000
        if len(trips) < target["min_trips"]:
            report("TRIPS", f"{start} • {len(trips)} aller-retour possibles en {target['trip_s']} s"
                   f" pour {target['min_trips']} visés")
        origins[start] = dict(trips_s=trips, too_far_s=distant, no_return=no_return, unreachable=unreachable)
    isolated = sorted(graph.keys() - reached)
    if isolated:
        report("ISOLATED", "Hors d’atteinte depuis toutes les origines • " + ", ".join(isolated))
    return origins, isolated


def failures(role, total, kinds, safe):
    if total < role["min_sites"]:
        yield "SPARSE"
    if total > role["max_sites"]:
        yield "CROWD"
    if kinds < role["min_kinds"]:
        yield "VARIETY"
    if not safe:
        yield "REFUGE"


def corridor(link, role, nearby, shelter, sites, report):
    """Balayer exactement les changements de couverture sur l'intérieur d'une liaison."""
    a, b, length = link["from"], link["to"], ms(link["s"])
    events = {0: [], length: []}

    def intervals(site, budget, left, right):
        # Une activité joignable par les deux bouts reste une seule possibilité.
        stop = min(length, max(0, budget - left)) if link.get("both") and left is not None else 0
        start = max(0, min(length, length + right - budget)) if right is not None else length
        spans = [(0, length)] if stop >= start else [(0, stop), (start, length)]
        for x, y in spans:
            if y > x:
                events.setdefault(x, []).append((site, 1))
                events.setdefault(y, []).append((site, -1))

    for site in nearby[a].keys() | nearby[b].keys():
        intervals(site, ms(role["reach_s"]), nearby[a].get(site), nearby[b].get(site))
    if "refuge_s" in role:
        intervals(None, ms(role["refuge_s"]), shelter.get(a), shelter.get(b))

    kinds, total, safe = Counter(), 0, "refuge_s" not in role
    points = sorted(events)
    gaps, coverage, low, high, diversity = {}, 0, len(sites), 0, len(sites)
    for x, y in zip(points, points[1:]):
        for key, delta in events[x]:
            if key is None:
                safe = delta == 1
            else:
                total += delta
                kinds[sites[key]] += delta
                if not kinds[sites[key]]:
                    del kinds[sites[key]]
        low, high, diversity = min(low, total), max(high, total), min(diversity, len(kinds))
        if total >= role["min_sites"]:
            coverage += y - x
        for code in failures(role, total, len(kinds), safe):
            spans = gaps.setdefault(code, [])
            if spans and spans[-1][1] == x:
                spans[-1][1] = y
            else:
                spans.append([x, y])
    for code, spans in gaps.items():
        x, y = max(spans, key=lambda span: span[1] - span[0])
        report(code, f"{a} → {b} • {link['role']} • intervalle maximal de {x / 1000:g} à {y / 1000:g} s"
               f" depuis {a} ({(y - x) / 1000:g} s)")
    ranges = {code: [[x / 1000, y / 1000] for x, y in spans] for code, spans in gaps.items()}
    return dict(start=a, end=b, min_sites=low, max_sites=high, min_kinds=diversity,
                covered_s=coverage / 1000, ranges_s=ranges)


def crossing(key, route, graph, sites, report):
    path = route["path"]
    elapsed, seen, gaps, beats = 0, set(), [], []
    last = 0
    for i, n in enumerate(path):
        if i:
            elapsed += graph[path[i - 1]][n]
        if n in sites and n not in seen:
            if beats and elapsed - last < ms(route.get("min_gap_s", 0)):
                report("CLUSTER", f"{key} • {beats[-1]['site']} et {n} à {(elapsed - last) / 1000:g} s")
            gaps.append((last, elapsed))
            seen.add(n)
            beats.append(dict(site=n, at_s=elapsed / 1000))
            last = elapsed
    gaps.append((last, elapsed))
    x, y = max(gaps, key=lambda span: span[1] - span[0])
    if y - x > ms(route["max_gap_s"]):
        report("GAP", f"{key} • {(y - x) / 1000:g} s sans nouveau site de {x / 1000:g} à {y / 1000:g} s")
    fastest, witness = None, []
    if path[0] != path[-1]:
        dist, prev = shortest(graph, [path[0]])
        best = dist[path[-1]]
        fastest = best / 1000
        witness = [path[-1]]
        while witness[-1] != path[0]:
            witness.append(prev[witness[-1]])
        witness.reverse()
        if best < ms(route.get("min_fastest_s", 0)):
            report("SHORTCUT" if best < elapsed else "SHORT",
                   f"{key} • {fastest:g} s sous le seuil de {route['min_fastest_s']} s • " + " → ".join(witness))
    return dict(time_s=elapsed / 1000, first_visits=beats, max_gap_s=(y - x) / 1000,
                fastest_s=fastest, fastest_path=witness)


def audit(plan):
    graph, reverse = network(plan)
    issues = []

    def report(code, detail):
        issues.append(dict(code=code, detail=detail))

    nodes, roles = plan["nodes"], plan["roles"]
    sites = {k: n["activity"] for k, n in nodes.items() if "activity" in n}
    origins, isolated = departures(plan, graph, reverse, sites, report)
    shelter, _ = shortest(reverse, [k for k, n in nodes.items() if n.get("refuge")])
    nearby = {k: {} for k in nodes}
    radius = max(ms(r["reach_s"]) for r in roles.values())
    for site in sites:
        distances, _ = shortest(reverse, [site], radius)
        for k, cost in distances.items():
            nearby[k][site] = cost
    locations, zones = {}, {}
    for key, node in nodes.items():
        r = roles[node["role"]]
        accessible = {n: t / 1000 for n, t in nearby[key].items() if t <= ms(r["reach_s"])}
        kinds = sorted({sites[n] for n in accessible})
        refuge = shelter[key] / 1000 if key in shelter else None
        safe = "refuge_s" not in r or (key in shelter and shelter[key] <= ms(r["refuge_s"]))
        for code in failures(r, len(accessible), len(kinds), safe):
            if code == "REFUGE":
                detail = "aucun refuge accessible" if refuge is None else f"refuge à {refuge:g} s"
            else:
                detail = f"{len(accessible)} site(s), {len(kinds)} type(s) en {r['reach_s']} s"
            report(code, f"{key} • {node['role']} • {detail}")
        locations[key] = dict(nearby_s=accessible, kinds=kinds, refuge_s=refuge)
        zone = zones.setdefault(node["zone"], dict(nodes=0, sites=0, kinds=Counter()))
        zone["nodes"] += 1
        if key in sites:
            zone["sites"] += 1
            zone["kinds"][sites[key]] += 1
    links = [corridor(link, roles[link["role"]], nearby, shelter, sites, report) for link in plan["links"]]
    total = sum(ms(link["s"]) for link in plan["links"])
    covered = sum(ms(link["covered_s"]) for link in links)
    routes = {k: crossing(k, route, graph, sites, report) for k, route in plan.get("routes", {}).items()}
    return dict(name=plan["name"], status="review" if issues else "within_model", issues=issues,
                origins=origins, isolated=isolated, zones=zones, nodes=locations, links=links,
                coverage_pct=100 * covered / total, routes=routes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(plan)
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"Plan invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['name']} • {result['status']} • couverture des axes {result['coverage_pct']:.2f} %")
        for key, origin in result["origins"].items():
            print(f"{key} • {len(origin['trips_s'])} aller-retour • {len(origin['no_return'])} sans retour")
        for key, route in result["routes"].items():
            print(f"{key} • {route['time_s']:g} s • intervalle maximal {route['max_gap_s']:g} s")
        for issue in result["issues"]:
            print(issue["code"], issue["detail"])
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
