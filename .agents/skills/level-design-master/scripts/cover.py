"""Chercher un trajet de jeu qui minimise la plus longue exposition continue aux adversaires fictifs."""

import heapq
import itertools
import sys

from audit import check, fields, named
from design_cli import finish, integer, run
from population import box, vector
from sightlines import VIEW, entry, probe, validate_view


def validate(plan):
    fields(plan, "name unit dimensions sample_ms max_exposed_ms max_travel_ms start exit "
           "nodes links threats blocks", "", "Abris")
    dim = integer(plan["dimensions"], "dimensions", 2, 3)
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    step = integer(plan["sample_ms"], "sample_ms", 1)
    integer(plan["max_exposed_ms"], "max_exposed_ms")
    integer(plan["max_travel_ms"], "max_travel_ms", 1)
    for k, lo, hi in (("nodes", 2, 256), ("threats", 1, 32), ("blocks", 0, 256)):
        data = plan[k]
        check(isinstance(data, dict) and lo <= len(data) <= hi and all(map(named, data)),
              f"Entre {lo} et {hi} éléments nommés requis • {k}")
    nodes, blocks = plan["nodes"], plan["blocks"]
    for k in ("start", "exit"):
        check(named(plan[k]) and plan[k] in nodes, f"Poste inconnu • {k}")
    check(plan["start"] != plan["exit"], "Départ et arrivée identiques")
    for key, block in blocks.items():
        fields(block, "box", "", key)
        box(block["box"], dim, key)
    for key, p in nodes.items():
        fields(p, "at stance", "", key)
        vector(p["at"], dim, key)
        check(named(p["stance"]), f"Posture requise • {key}")
    for key, v in plan["threats"].items():
        fields(v, VIEW, "", key)
        validate_view(v, dim, key)
    for key, p in itertools.chain(nodes.items(), plan["threats"].items()):
        check(all(entry(p["at"], p["at"], b["box"]) is None for b in blocks.values()),
              f"Point dans un obstacle • {key}")

    links = plan["links"]
    check(isinstance(links, list) and 1 <= len(links) <= 1024, "Entre 1 et 1024 trajets requis")
    seen, samples = set(), len(nodes)
    for i, link in enumerate(links):
        fields(link, "from to ms", "", f"links[{i}]")
        a, b = link["from"], link["to"]
        check(named(a) and a in nodes and named(b) and b in nodes and a != b,
              f"Extrémités invalides • links[{i}]")
        check((a, b) not in seen, f"Trajet répété • {a} vers {b}")
        seen.add((a, b))
        length = integer(link["ms"], "ms", 1)
        samples += 2*((length+step-1)//step) - 1
    check(samples <= 120_000 and samples * len(plan["threats"]) * (len(blocks)+1) <= 2_000_000,
          "Trop de sondes. Découper la scène ou augmenter sample_ms")


def visible(plan, at):
    return [k for k, v in plan["threats"].items()
            if probe(plan["blocks"], "fire", v["at"], at, v["range"], v)["result"] == "clear"]


def measure(plan, link, points):
    """Classer chaque tranche à partir des deux bornes et du milieu."""
    a, b, ms = link["from"], link["to"], link["ms"]
    first = plan["nodes"][a]["at"]
    last = plan["nodes"][b]["at"]

    def sample(t):
        # Combinaison convexe pour éviter les débordements de last - first.
        fraction = t / ms
        return visible(plan, [x*(1-fraction) + y*fraction for x, y in zip(first, last)])

    previous, seen = points[a]["threats"], set()
    prefix = tail = peak = total = 0
    step = plan["sample_ms"]
    for t in range(0, ms, step):
        end = min(ms, t+step)
        following = points[b]["threats"] if end == ms else sample(end)
        exposed = previous + sample((t+end)/2) + following
        if exposed:
            seen.update(exposed)
            if prefix == t:
                prefix = end
            tail += end-t
            peak = max(peak, tail)
            total += end-t
        else:
            tail = 0
        previous = following
    return dict(link, prefix_ms=prefix, suffix_ms=tail, peak_ms=peak, exposed_ms=total, threats=sorted(seen))


def advance(cost, segment):
    peak, travel, tail = cost
    peak = max(peak, segment["peak_ms"], tail+segment["prefix_ms"])
    if segment["suffix_ms"] == segment["ms"]:
        tail += segment["ms"]
    else:
        tail = segment["suffix_ms"]
    return peak, travel+segment["ms"], tail


def describe(start, trace):
    steps = []
    while trace:
        segment, trace = trace
        steps.append(segment)
    cost = (0, 0, 0)
    segments = []
    for segment in reversed(steps):
        cost = advance(cost, segment)
        segments.append(dict(segment, carry_ms=cost[2]))
    return dict(path=[start]+[s["to"] for s in segments], peak_ms=cost[0], travel_ms=cost[1],
                exposed_ms=sum(s["exposed_ms"] for s in segments), segments=segments)


def search(plan, graph, fastest=False):
    """Conserver les états non dominés en durée, pic et exposition encore en cours."""
    start = plan["start"]
    labels = {k: set() for k in graph}
    labels[start].add((0, 0, 0))
    serial = itertools.count()
    queue = [((0, 0, 0), next(serial), start, None)]
    comparisons = 0
    while queue:
        cost, _, key, trace = heapq.heappop(queue)
        if cost not in labels[key]:
            continue
        if key == plan["exit"]:
            return describe(start, trace)
        for seg in graph[key]:
            candidate = advance(cost, seg)
            if fastest:
                candidate = (0, candidate[1], 0)
            elif candidate[1] > plan["max_travel_ms"]:
                continue
            pool = labels[seg["to"]]
            comparisons += len(pool)+1
            check(comparisons <= 1_000_000, "Recherche trop vaste. Découper la scène")
            peak, travel, tail = candidate
            if any(p <= peak and t <= travel and s <= tail for p, t, s in pool):
                continue
            pool.difference_update([(p, t, s) for p, t, s in pool if peak <= p and travel <= t and tail <= s])
            pool.add(candidate)
            heapq.heappush(queue, (candidate, next(serial), seg["to"], (seg, trace)))
    return None


def audit(plan):
    validate(plan)
    nodes = plan["nodes"]
    points = {k: dict(stance=p["stance"], threats=visible(plan, p["at"])) for k, p in nodes.items()}
    graph = {k: [] for k in nodes}
    blocked, issues = [], []
    for link in plan["links"]:
        a, b = link["from"], link["to"]
        hits = [k for k, obj in plan["blocks"].items()
                if entry(nodes[a]["at"], nodes[b]["at"], obj["box"]) is not None]
        if hits:
            blocked.append(dict(link, obstacles=hits))
        else:
            graph[a].append(measure(plan, link, points))

    fastest = search(plan, graph, fastest=True)
    route = None
    if fastest is None:
        issues.append(dict(code="NO_COVER_ROUTE", detail="Aucun trajet praticable entre le départ et l’arrivée"))
    elif fastest["travel_ms"] > plan["max_travel_ms"]:
        issues.append(dict(code="COVER_TIME", detail=f"Au moins {fastest['travel_ms']} ms de trajet "
                           f"pour {plan['max_travel_ms']} ms disponibles"))
    else:
        route = search(plan, graph)
        check(route is not None, "Aucun trajet retrouvé dans le budget")
        if route["peak_ms"] > plan["max_exposed_ms"]:
            issues.append(dict(code="LONG_EXPOSURE", detail=f"Meilleur pic sous la limite de durée "
                               f"• {route['peak_ms']} ms à découvert pour {plan['max_exposed_ms']} ms admises"))
    return finish(plan["name"], issues, sample_ms=plan["sample_ms"], points=points,
                  blocked_links=blocked, fastest=fastest, route=route)


def render(r):
    lines = [f"Pas de mesure {r['sample_ms']} ms • {len(r['blocked_links'])} trajet(s) bloqué(s)"]
    for key, title in (("fastest", "Plus rapide"), ("route", "Exposition continue minimale")):
        path = r[key]
        if path:
            names = [f"{k} ({r['points'][k]['stance']})" for k in path["path"]]
            lines.append(f"{title} • {' → '.join(names)}")
            lines.append(f"Trajet {path['travel_ms']} ms • pic {path['peak_ms']} ms "
                         f"• cumul {path['exposed_ms']} ms")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(run(audit, render, __doc__))
