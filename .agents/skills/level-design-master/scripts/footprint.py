"""Mesurer l'espace réellement parcouru, les retours et la proximité des décisions en 2D et 3D."""

import math
from collections import defaultdict
from audit import check, fields, named, number
from design_cli import finish, integer, run


def vector(v, dim):
    check(isinstance(v, list) and len(v) == dim and all(
        type(q) in (float, int) and abs(q) <= 1e10 for q in v), "Coordonnées invalides")
    return v


def snap(x):
    """Conserver les faces décimales malgré l’arrondi de la division binaire."""
    nearest = round(x)
    if abs(x-nearest) <= min(1e-8, 4*math.ulp(max(1, abs(x)))):
        return nearest
    return x


def pieces(a, b, origin, size, remaining):
    """Découpage analytique de chaque segment par les faces des cellules."""
    norm = math.dist(a, b)
    if not norm:
        return
    times = {0.0, 1.0}
    for lo, hi, zero, step in zip(a, b, origin, size):
        if lo == hi:
            continue
        left = math.floor(snap((min(lo, hi)-zero)/step))+1
        right = math.ceil(snap((max(lo, hi)-zero)/step))
        check(right-left <= remaining, "Trop de cellules traversées")
        for i in range(left, right):
            t = (zero + i*step - lo) / (hi - lo)
            if 0 < t < 1:
                times.add(t)
    cuts = sorted(times)
    for start, end in zip(cuts, cuts[1:]):
        if end - start <= 1e-13:
            continue
        t = (start + end)/2
        cell = tuple(math.floor(snap(((x-z)+(y-x)*t)/w)) for x, y, z, w in zip(a, b, origin, size))
        yield cell, norm*(end-start)


def audit(plan):
    fields(plan, "name unit origin cell path decisions targets", "", "Empreinte")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    origin, size, path = plan["origin"], plan["cell"], plan["path"]
    check(isinstance(origin, list) and len(origin) in (2, 3), "Origine 2D ou 3D")
    dim = len(origin)
    vector(origin, dim)
    check(all(n >= 1e-4 for n in vector(size, dim)), "Dimensions de cellule insuffisantes")
    check(isinstance(path, list) and 2 <= len(path) <= 50000, "De 2 à 50 000 sommets de parcours")
    for p in path:
        vector(p, dim)
    decisions = plan["decisions"]
    check(isinstance(decisions, dict) and len(decisions) <= 1500 and all(map(named, decisions)),
          "Jusqu’à 1 500 décisions distinctes")
    for point in decisions.values():
        vector(point, dim)
    t = plan["targets"]
    fields(t, "min_cells max_revisit_pct radius max_local", "min_extent", "Cibles")
    integer(t["min_cells"], "min_cells", 1)
    integer(t["max_local"], "max_local", 1)
    check(number(t["max_revisit_pct"], "max_revisit_pct") <= 100, "Pourcentage invalide")
    number(t["radius"], "radius", True)
    number(t.get("min_extent", 0), "min_extent")
    visits, lengths = defaultdict(int), defaultdict(float)
    last = None
    budget = 200000
    total = again = 0.0
    for a, b in zip(path, path[1:]):
        for key, distance in pieces(a, b, origin, size, budget):
            budget -= 1
            check(budget >= 0, "Découper le parcours par secteur")
            if last != key:
                visits[key] += 1
            if visits[key] > 1:
                again += distance
            lengths[key] += distance
            total += distance
            last = key
    check(total > 0, "Aucun déplacement mesurable")
    ratio = again/total*100
    extent = max(math.dist(path[0], p) for p in path)
    hot = dict(center=None, near=[])
    for key, point in decisions.items():
        local = [k for k, other in decisions.items() if math.dist(point, other) <= t["radius"]]
        if len(local) > len(hot["near"]):
            hot = dict(center=key, near=local)
    issues = []
    if len(visits) < t["min_cells"]:
        issues.append(dict(code="FEW_CELLS", detail=f"{len(visits)} cellules parcourues pour {t['min_cells']} visées"))
    if ratio > t["max_revisit_pct"] + 1e-8:
        issues.append(dict(code="REVISIT", detail=f"{ratio:.1f} % du trajet dans des cellules déjà quittées"))
    if extent < t.get("min_extent", 0):
        issues.append(dict(code="EXTENT", detail=f"Éloignement maximal de {extent:g} {plan['unit']}"))
    if len(hot["near"]) > t["max_local"]:
        issues.append(dict(code="LOCAL_CLUSTER", detail=f"Autour de {hot['center']} • " + ", ".join(hot["near"])))
    top = sorted(visits, key=lambda k: (-visits[k], -lengths[k], k))
    return finish(plan["name"], issues, unit=plan["unit"], distance=total, extent=extent,
                  cells=len(visits), revisit_pct=ratio, revisit_distance=again,
                  hot=hot, radius=t["radius"], path=path, decisions=decisions,
                  busiest=[dict(cell=list(k), entries=visits[k], distance=lengths[k]) for k in top[:10]])


def render(r):
    return (f"{r['distance']:.1f} {r['unit']} parcourus dans {r['cells']} cellules • "
            f"{r['revisit_pct']:.1f} % en revisite • éloignement maximal {r['extent']:.1f} {r['unit']}\n"
            f"Décisions proches • {', '.join(r['hot']['near']) or 'aucune'}")


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
