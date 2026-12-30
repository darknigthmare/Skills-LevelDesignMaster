"""Répartir des adversaires immobiles selon la première exposition et les tirs simultanés."""

from collections import Counter, namedtuple
from math import cos, hypot, radians, sin

from audit import check, fields, named, number
from design_cli import finish, integer, run

BEARINGS = list(range(0, 360, 45))
Pose = namedtuple("Pose", "cell angle seen rays bit")


def validate(plan):
    fields(plan, "name grid route roles budget max_pressure safe_steps min_spacing",
           "min_first_gap min_exposed max_states", "Défense")
    check(named(plan["name"]), "Nom vide")
    grid, path, roles = plan["grid"], plan["route"], plan["roles"]
    check(isinstance(grid, list) and 1 <= len(grid) <= 128 and isinstance(grid[0], str)
          and 1 <= len(grid[0]) <= 128 and all(isinstance(row, str) and len(row) == len(grid[0])
          and set(row) <= set("#F.=D") for row in grid), "Grille rectangulaire attendue • # F . = D")
    check(isinstance(path, list) and 2 <= len(path) <= 256, "De 2 à 256 étapes requises")
    for i, cell in enumerate(path):
        check(isinstance(cell, list) and len(cell) == 2 and all(type(v) is int for v in cell),
              f"Coordonnées entières requises • étape {i}")
        x, y = cell
        check(0 <= x < len(grid[0]) and 0 <= y < len(grid) and grid[y][x] in ".=D",
              f"Étape {i} hors du sol praticable")
        if i:
            check(abs(path[i-1][0]-x) + abs(path[i-1][1]-y) == 1, f"Route discontinue à l’étape {i}")
    integer(plan["budget"], "budget")
    integer(plan["max_pressure"], "max_pressure")
    integer(plan["safe_steps"], "safe_steps", 1, len(path))
    integer(plan.get("min_first_gap", 0), "min_first_gap", 0, len(path))
    integer(plan.get("min_exposed", 1), "min_exposed", 1, len(path))
    integer(plan.get("max_states", 30000), "max_states", 1, 200000)
    check(1 <= number(plan["min_spacing"], "min_spacing") <= 256, "Espacement hors limites")
    check(isinstance(roles, dict) and 1 <= len(roles) <= 8 and all(map(named, roles)),
          "De 1 à 8 rôles nommés")
    work = len(grid) * len(grid[0]) * len(path)
    check(work <= 64000 and work * len(roles) <= 160000, "Découper le parcours ou réduire la grille")
    for key, r in roles.items():
        fields(r, "count cost weight range fov_deg first_pct", "hold_steps facings", key)
        q, window = r["count"], r["first_pct"]
        check(isinstance(q, list) and len(q) == 3 and all(type(v) is int for v in q)
              and 0 <= q[0] <= q[1] <= q[2] <= 16, f"Effectifs minimum, cible et plafond invalides • {key}")
        for k in ("cost", "weight"):
            integer(r[k], k, 1)
        integer(r.get("hold_steps", 1), "hold_steps", 1, len(path))
        check(number(r["range"], key, True) <= 256 and number(r["fov_deg"], key, True) <= 360,
              f"Portée ou cône hors limites • {key}")
        check(isinstance(window, list) and len(window) == 2 and all(type(v) is int for v in window)
              and 0 <= window[0] <= window[1] <= 100, f"Fenêtre en pourcentage invalide • {key}")
        angles = r.get("facings", BEARINGS)
        check(isinstance(angles, list) and 1 <= len(angles) <= 8
              and all(type(v) is int and 0 <= v < 360 for v in angles) and len(set(angles)) == len(angles),
              f"Orientations distinctes de 0 à 359 degrés requises • {key}")
    check(1 <= sum(r["count"][2] for r in roles.values()) <= 16, "Plafond global de 1 à 16 postes")


def ray(a, b):
    """Cases touchées entre deux centres, origine exclue, contacts par les coins inclus."""
    x, y = a
    dx, dy = abs(b[0]-x), abs(b[1]-y)
    sx, sy = (1 if b[0] > x else -1), (1 if b[1] > y else -1)
    i = j = 0
    while i < dx or j < dy:
        d = (2*i+1)*dy - (2*j+1)*dx
        if not d:
            yield x+sx, y
            yield x, y+sy
        if d <= 0:
            x, i = x+sx, i+1
        if d >= 0:
            y, j = y+sy, j+1
        yield x, y


def floor(grid, path):
    start = tuple(path[0])
    queue, visited = [start], {start}
    for x, y in queue:
        for a, b in ((x+1, y), (x, y+1), (x-1, y), (x, y-1)):
            if (0 <= a < len(grid[0]) and 0 <= b < len(grid)
                    and grid[b][a] in ".=D" and (a, b) not in visited):
                visited.add((a, b))
                queue.append((a, b))
    return sorted((x, y) for x, y in visited - set(map(tuple, path)) if grid[y][x] == ".")


def candidates(plan, rejected):
    grid, path, roles = plan["grid"], plan["route"], plan["roles"]
    pools = {k: [] for k in roles}
    directions = {k: [(a, cos(radians(a)), sin(radians(a))) for a in sorted(role.get("facings", BEARINGS))]
                  for k, role in roles.items()}
    max_range = max(role["range"] for role in roles.values())
    width = len(grid[0])
    for point in floor(grid, path):
        x, y = point
        bit = 1 << (y*width+x)
        clear = []
        for i, (a, b) in enumerate(path):
            d = hypot(a-x, b-y)
            if d > max_range:
                continue
            mask = 0
            for u, v in ray(point, (a, b)):
                if grid[v][u] in "#F":
                    break
                mask |= 1 << (v*width+u)
            else:
                clear.append((i, d, (a-x)/d, (b-y)/d, mask))
        for key, role in roles.items():
            low, high = role["first_pct"]
            threshold = cos(radians(role["fov_deg"]/2))
            best = {}
            for angle, vx, vy in directions[key]:
                hits = [(i, m, vx*ux+vy*uy) for i, d, ux, uy, m in clear
                        if d <= role["range"] and vx*ux+vy*uy >= threshold - 1e-12]
                if not hits:
                    rejected["blind"] += 1
                    continue
                first = hits[0][0]
                if first < plan["safe_steps"]:
                    rejected["entry"] += 1
                    continue
                if not low*(len(path)-1) <= first*100 <= high*(len(path)-1):
                    rejected["window"] += 1
                    continue
                hold = role.get("hold_steps", 1)
                if len(hits) < hold or hits[hold-1][0] != first+hold-1:
                    rejected["hold"] += 1
                    continue
                seen = tuple(h[0] for h in hits)
                rays = 0
                for _, mask, _ in hits:
                    rays |= mask
                rank = (abs(first*200 - (low+high)*(len(path)-1)), -len(hits),
                        -round(sum(h[2] for h in hits), 10), y, x, angle)
                # Deux orientations aux mêmes expositions ont les mêmes conflits.
                if seen not in best or rank < best[seen][0]:
                    best[seen] = (rank, Pose(point, angle, seen, rays, bit))
            pools[key].extend(best.values())
    return {k: [p for _, p in sorted(rows)] for k, rows in pools.items()}


class Exhausted(Exception):
    pass


def explain(plan, spots, rejected):
    """Distinguer les bornes déjà contradictoires des rejets pendant la recherche."""
    notes = []
    minimum = sum(r["count"][0]*r["cost"] for r in plan["roles"].values())
    if minimum > plan["budget"]:
        notes.append(f"Coût minimal {minimum} pour un budget de {plan['budget']}")
    if plan.get("min_exposed", 1) > len(plan["route"])-plan["safe_steps"]:
        notes.append("Trop d’étapes à exposer après la zone protégée")
    for key in sorted(spots):
        r = plan["roles"][key]
        if r["count"][0] > spots[key]:
            notes.append(f"{key} • {spots[key]} cases envisageables pour {r['count'][0]} postes requis")
        if r["count"][0] and r["weight"] > plan["max_pressure"]:
            notes.append(f"{key} dépasse à lui seul le plafond de pression")
    if not notes:
        labels = dict(spacing="proximité", gap="alertes rapprochées", ally="allié en ligne de tir",
                      pressure="pression", exposure="exposition", budget="budget", spots="cases disponibles")
        notes = [f"{v} ({rejected[k]})" for k, v in labels.items() if rejected[k]]
        return "Aucun placement compatible. Rejets observés • " + ", ".join(notes)
    return ". ".join(notes)


def audit(plan):
    validate(plan)
    roles, path = plan["roles"], plan["route"]
    rejected = Counter()
    pools = candidates(plan, rejected)
    keys = sorted(roles, key=lambda k: (len(pools[k]), k))
    spots = {k: len({p.cell for p in pools[k]}) for k in keys}
    elapsed, limit = 0, plan.get("max_states", 30000)
    gap, spacing = plan.get("min_first_gap", 0), plan["min_spacing"]
    pressure, chosen = [0]*len(path), []

    def charge():
        nonlocal elapsed
        if elapsed >= limit:
            raise Exhausted
        elapsed += 1

    def place(order, i=0, start=0):
        if i == len(order):
            if sum(bool(n) for n in pressure) >= plan.get("min_exposed", 1):
                return True
            rejected["exposure"] += 1
            return False
        key = order[i]
        weight = roles[key]["weight"]
        for j in range(start, len(pools[key])):
            charge()
            pose = pools[key][j]
            x, y = pose.cell
            if any(hypot(x-p.cell[0], y-p.cell[1]) < spacing for _, p in chosen):
                rejected["spacing"] += 1
                continue
            if any(abs(pose.seen[0]-p.seen[0]) < gap for _, p in chosen):
                rejected["gap"] += 1
                continue
            if any(pose.bit & p.rays or p.bit & pose.rays for _, p in chosen):
                rejected["ally"] += 1
                continue
            if any(pressure[t] + weight > plan["max_pressure"] for t in pose.seen):
                rejected["pressure"] += 1
                continue
            chosen.append((key, pose))
            for t in pose.seen:
                pressure[t] += weight
            if place(order, i+1, j+1 if i+1 < len(order) and order[i+1] == key else 0):
                return True
            chosen.pop()
            for t in pose.seen:
                pressure[t] -= weight
        return False

    def assign(i, left, cost, order):
        charge()
        if i == len(keys):
            return left == 0 and place(order)
        key = keys[i]
        r = roles[key]
        low, goal, high = r["count"]
        for n in sorted(range(low, high+1), key=lambda n: (abs(n-goal), n)):
            delta = abs(n-goal)
            if delta > left:
                continue
            if n > spots[key]:
                rejected["spots"] += 1
                continue
            if n and r["weight"] > plan["max_pressure"]:
                rejected["pressure"] += 1
                continue
            new_cost = cost + n*r["cost"]
            if new_cost > plan["budget"]:
                rejected["budget"] += 1
                continue
            if assign(i+1, left-delta, new_cost, order+[key]*n):
                return True
        return False

    issues, solved, complete = [], False, True
    try:
        # Le premier résultat minimise la somme des écarts absolus aux effectifs cibles.
        for d in range(1+sum(max(goal-low, high-goal) for low, goal, high in
                             (r["count"] for r in roles.values()))):
            if assign(0, d, 0, []):
                solved = True
                break
    except Exhausted:
        complete = False
        issues.append(dict(code="DEFENDER_LIMIT", detail=f"Recherche interrompue après {elapsed} états"))
    if complete and not solved:
        issues.append(dict(code="NO_DEFENSE", detail=explain(plan, spots, rejected)))
    if not solved:
        chosen.clear()
        pressure = [0]*len(path)
    counts = {key: 0 for key in keys}
    placements = []
    for key, pose in sorted(chosen, key=lambda item: (item[1].seen[0], item[0], item[1].cell)):
        counts[key] += 1
        placements.append(dict(id=f"{key}-{counts[key]}", role=key, at=list(pose.cell), yaw_deg=pose.angle,
                               first_step=pose.seen[0], visible_steps=list(pose.seen), weight=roles[key]["weight"]))
    return finish(plan["name"], issues, solved=solved, complete=complete, states=elapsed,
                  placements=placements, counts=counts, peak_pressure=max(pressure), pressure=pressure,
                  first_danger=placements[0]["first_step"] if solved else None,
                  cost=sum(counts[k]*roles[k]["cost"] for k in keys), deviation=d if solved else None,
                  spots=spots, rejected=dict(sorted(rejected.items())))


def render(r):
    if not r["solved"]:
        return "Aucun dispositif retenu" if r["complete"] else "Recherche incomplète"
    lines = [f"{len(r['placements'])} postes • coût {r['cost']} • écart aux cibles {r['deviation']}",
             f"Premier danger à l’étape {r['first_danger']} • pic de pression {r['peak_pressure']}"]
    for p in r["placements"]:
        lines.append(f"{p['id']} en {p['at']} • {p['yaw_deg']}° • étapes exposées {p['visible_steps']}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
