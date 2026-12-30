"""Détecter les contacts entre trajectoires continues et tester un changement de départ."""

from itertools import combinations
import math

from audit import check, fields, named, number
from design_cli import finish, integer, run


def validate(plan):
    fields(plan, "name dimensions unit clearance actors", "", "Circulation")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    dim = integer(plan["dimensions"], "dimensions", 2, 3)
    check(number(plan["clearance"], "clearance") <= 1e8, "Dégagement excessif")
    actors = plan["actors"]
    check(isinstance(actors, dict) and 2 <= len(actors) <= 150 and all(map(named, actors)),
          "De 2 à 150 acteurs nommés")
    work, options = 0, []
    for key, a in actors.items():
        fields(a, "kind radius start_ms path", "starts_ms present_ms", key)
        check(named(a["kind"]) and 1e-6 <= number(a["radius"], key) <= 1e8,
              f"Rôle ou rayon incorrect • {key}")
        start = integer(a["start_ms"], key)
        starts = a.get("starts_ms", [])
        check(isinstance(starts, list) and len(starts) <= 64, "Jusqu’à 64 départs admissibles")
        for t in starts:
            integer(t, "starts_ms")
            if t != start:
                options.append((abs(t-start), key, t))
        check(len(set(starts)) == len(starts), "Départ en double")
        path = a["path"]
        check(isinstance(path, list) and 2 <= len(path) <= 10000, f"De 2 à 10 000 points • {key}")
        prev = -1
        for row in path:
            check(isinstance(row, list) and len(row) == dim + 1 and
                  all(type(x) in (float, int) and abs(x) <= 1e8 for x in row[1:]),
                  f"Point de trajectoire invalide • {key}")
            check(integer(row[0], key) > prev, f"Temps strictement croissants • {key}")
            prev = row[0]
        check(path[0][0] == 0, "Les temps de trajet partent de zéro")
        if "present_ms" in a:
            span = a["present_ms"]
            check(isinstance(span, list) and len(span) == 2 and
                  integer(span[0], key) <= min([start]+starts) and
                  integer(span[1], key) >= max([start]+starts)+prev,
                  f"Présence trop courte pour les départs admissibles • {key}")
        work += len(path) + 2
    check((1 + len(options)) * (len(actors)-1) * work <= 2000000,
          "Trop de segments à comparer. Isoler une zone et limiter les créneaux")
    return sorted(options)


def trace(actor, start):
    rows = [(start+r[0], r[1:]) for r in actor["path"]]
    if "present_ms" in actor:
        begin, end = actor["present_ms"]
        if begin < start:
            rows.insert(0, (begin, rows[0][1]))
        if end > rows[-1][0]:
            rows.append((end, rows[-1][1]))
    return rows


def position(p, q, time):
    t = (time-p[0])/(q[0]-p[0])
    return [x + t*(y-x) for x, y in zip(p[1], q[1])]


def nearest(a, b):
    """Minimum de la distance relative sur chaque intervalle commun, bornes comprises."""
    i = j = 0
    best = None
    while i+1 < len(a) and j+1 < len(b):
        left = max(a[i][0], b[j][0])
        right = min(a[i+1][0], b[j+1][0])
        if left <= right:
            x, y = position(a[i], a[i+1], left), position(b[j], b[j+1], left)
            u, v = position(a[i], a[i+1], right), position(b[j], b[j+1], right)
            offset = [p-q for p, q in zip(x, y)]
            delta = [(p-q)-d for p, q, d in zip(u, v, offset)]
            square = sum(d*d for d in delta)
            fraction = -sum(d*r for d, r in zip(offset, delta))/square if square else 0
            fraction = min(1, max(0, fraction))
            px = [p + (q-p)*fraction for p, q in zip(x, u)]
            py = [p + (q-p)*fraction for p, q in zip(y, v)]
            distance = math.dist(px, py)
            if best is None or distance < best["distance"]:
                best = dict(distance=distance, at_ms=left + fraction*(right-left), positions=[px, py])
        end_a, end_b = a[i+1][0], b[j+1][0]
        if end_a <= end_b:
            i += 1
        if end_a >= end_b:
            j += 1
    return best


def measure(plan, change=None):
    actors = plan["actors"]
    traces = {k: trace(a, change[1] if change and change[0] == k else a["start_ms"])
              for k, a in actors.items()}
    closest, conflicts = None, []
    for a, b in combinations(sorted(actors), 2):
        hit = nearest(traces[a], traces[b])
        if hit is None:
            continue
        gap = hit["distance"] - (actors[a]["radius"] + actors[b]["radius"])
        required = plan["clearance"]
        hit.update(actors=[a, b], gap=gap, required=required)
        if closest is None or gap < closest["gap"]:
            closest = hit
        if gap < required - 1e-8:
            conflicts.append(hit)
    return closest, conflicts


def audit(plan):
    choices = validate(plan)
    closest, conflicts = measure(plan)
    issues, proposal, tested = [], None, 0
    for hit in conflicts:
        who = " et ".join(hit["actors"])
        code = "TRAFFIC_COLLISION" if hit["gap"] < -1e-8 else "TRAFFIC_GAP"
        issues.append(dict(code=code, detail=f"{who} • à {hit['at_ms']:.2f} ms, "
                           f"écart entre bords de {hit['gap']:.4g} {plan['unit']}"))
    if conflicts:
        for cost, key, time in choices:
            if not all(key in hit["actors"] for hit in conflicts):
                continue
            tested += 1
            near, remaining = measure(plan, (key, time))
            if not remaining:
                start = plan["actors"][key]["start_ms"]
                proposal = dict(actor=key, was_ms=start, start_ms=time, offset_ms=time-start, closest=near)
                break
        if not proposal:
            issues.append(dict(code="TRAFFIC_UNRESOLVED",
                               detail="Aucun changement d’un seul départ admissible ne libère tous les passages"))
    return finish(plan["name"], issues, unit=plan["unit"], closest=closest, conflicts=conflicts,
                  tested=tested, proposal=proposal)


def render(r):
    c = r["closest"]
    if not c:
        return "Aucune présence simultanée dans les relevés"
    msg = (f"{' et '.join(c['actors'])} • écart minimal de {c['gap']:.4g} {r['unit']} "
           f"à {c['at_ms']:.2f} ms • {len(r['conflicts'])} paire(s) en défaut")
    p = r["proposal"]
    if p:
        msg += f"\nDécaler {p['actor']} de {p['offset_ms']:+d} ms • nouveau départ à {p['start_ms']} ms"
    return msg


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
