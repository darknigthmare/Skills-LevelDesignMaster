"""Placer une première tranche de bâtiments en conservant la desserte et une extension."""

from collections import Counter, deque

from audit import check, fields, named
from design_cli import finish, integer, run

MAX_WORK = 5_000_000


class SearchLimit(Exception):
    """Le budget de recherche est épuisé."""


def pair(value, label, low, high):
    check(isinstance(value, list) and len(value) == 2, f"Paire de coordonnées requise • {label}")
    return tuple(integer(n, label, low, maximum) for n, maximum in zip(value, high))


def orientations(key, spec, width, height):
    fields(spec, "size entrances", "rotations at", key)
    w, h = pair(spec["size"], key, 1, (64, 64))
    raw = spec["entrances"]
    check(isinstance(raw, list) and 1 <= len(raw) <= 8, f"De 1 à 8 entrées • {key}")
    doors = [pair(v, key, -1, (w, h)) for v in raw]
    check(len(set(doors)) == len(doors), f"Entrée répétée • {key}")
    for x, y in doors:
        check((x in (-1, w) and 0 <= y < h) or (y in (-1, h) and 0 <= x < w),
              f"Chaque entrée touche un bord depuis l’extérieur • {key}")
    angles = spec.get("rotations", [0])
    check(isinstance(angles, list) and 1 <= len(angles) <= 4 and
          all(type(a) is int and a in (0, 90, 180, 270) for a in angles) and
          len(set(angles)) == len(angles), f"Rotations invalides • {key}")
    anchor = pair(spec["at"], key, 0, (width - 1, height - 1)) if "at" in spec else None
    shapes = {}
    for angle in range(0, 360, 90):
        shapes[angle] = (w, h, doors)
        doors = [(h - 1 - y, x) for x, y in doors]
        w, h = h, w
    return [(angle, *shapes[angle], anchor) for angle in angles]


def audit(plan):
    fields(plan, "name rows build expand", "access max_steps max_states", "Parcelles")
    check(named(plan["name"]), "Nom requis")
    rows = plan["rows"]
    check(isinstance(rows, list) and 1 <= len(rows) <= 64 and
          all(isinstance(s, str) and 1 <= len(s) <= 64 and len(s) == len(rows[0])
              and set(s) <= set(".#=S") for s in rows), "Grille rectangulaire de 1 à 64 cases par côté")
    width, height = len(rows[0]), len(rows)
    terrain = {(x, y): v for y, row in enumerate(rows) for x, v in enumerate(row)}
    starts = [p for p, v in terrain.items() if v == "S"]
    check(len(starts) == 1, "Une seule origine S requise")
    start = starts[0]
    existing = plan.get("access", {})
    check(isinstance(existing, dict) and len(existing) <= 32 and all(map(named, existing)),
          "Accès existants invalides")
    access = {k: [pair(v, k, 0, (width - 1, height - 1))] for k, v in existing.items()}
    stages, options = {}, {}
    for stage in ("build", "expand"):
        group = plan[stage]
        check(isinstance(group, dict) and 1 <= len(group) <= 8 and all(map(named, group)),
              f"De 1 à 8 bâtiments par tranche • {stage}")
        for key, spec in group.items():
            check(key not in access and key not in stages, f"Identifiant répété • {key}")
            stages[key] = stage
            options[key] = orientations(key, spec, width, height)
    max_states = integer(plan.get("max_states", 25_000), "max_states", 1, 100_000)
    max_steps = integer(plan.get("max_steps", width * height), "max_steps")
    free = {p for p, tile in terrain.items() if tile == "."} - {v[0] for v in access.values()}
    ground = {p for p, tile in terrain.items() if tile != "#"}
    order = list(options)
    required = {k: sum(b["size"][0] * b["size"][1] for b in plan[k].values())
                for k in ("build", "expand")}
    states = work = 0
    first = solution = None
    rejects = Counter()
    issues = []

    def routes(occupied):
        """Un parcours en largeur dessert toutes les entrées, y compris les anciennes."""
        nonlocal work
        pending = {p for doors in access.values() for p in doors}
        if not pending <= ground or not pending.isdisjoint(occupied):
            return None, "entrance_blocked"
        parent = {start: None}
        distance = {start: 0}
        queue = deque([start])
        while pending and queue:
            if work >= MAX_WORK:
                raise SearchLimit
            work += 1
            x, y = queue.popleft()
            pending.discard((x, y))
            for p in ((x+1, y), (x, y+1), (x-1, y), (x, y-1)):
                if p in ground and p not in occupied and p not in parent:
                    parent[p] = (x, y)
                    distance[p] = distance[x, y] + 1
                    queue.append(p)
        if pending:
            return None, "unreachable"
        if any(distance[p] > max_steps for doors in access.values() for p in doors):
            return None, "walk_limit"
        return parent, None

    def snapshot(placed, parent):
        def route(p):
            path = []
            while p is not None:
                path.append(list(p))
                p = parent[p]
            return dict(steps=len(path)-1, path=path[::-1])

        return dict(buildings=placed.copy(), routes={key: [route(p) for p in doors]
                                                    for key, doors in access.items()})

    def search(depth, occupied, placed):
        nonlocal states, work, first, solution
        key = order[depth]
        for angle, w, h, doors, anchor in options[key]:
            origins = ([anchor] if anchor is not None else
                       ((x, y) for y in range(height-h+1) for x in range(width-w+1)))
            for x, y in origins:
                if states >= max_states or work + w*h > MAX_WORK:
                    raise SearchLimit
                states += 1
                work += w*h
                cells = {(x+i, y+j) for i in range(w) for j in range(h)}
                if not cells <= free or not cells.isdisjoint(occupied):
                    rejects["footprint"] += 1
                    continue
                access[key] = [(x+i, y+j) for i, j in doors]
                taken = occupied | cells
                parent, reason = routes(taken)
                if reason:
                    rejects[reason] += 1
                else:
                    placed[key] = dict(stage=stages[key], at=[x, y], size=[w, h], rotation=angle,
                                       entrances=[list(p) for p in access[key]])
                    if depth + 1 == len(plan["build"]) and first is None:
                        first = snapshot(placed, parent)
                        if sum(required.values()) > len(free):
                            return True
                    if depth + 1 == len(order):
                        solution = snapshot(placed, parent)
                        return True
                    if search(depth + 1, taken, placed):
                        return True
                    del placed[key]
                del access[key]
        return False

    complete = True
    _, baseline = routes(set())
    if baseline:
        detail = {"entrance_blocked": "Seuil obstrué", "unreachable": "Chemin coupé",
                  "walk_limit": "Trajet trop long"}[baseline]
        issues.append(dict(code="ACCESS", detail=f"{detail} avant construction"))
    else:
        try:
            if required["build"] <= len(free):
                search(0, set(), {})
        except SearchLimit:
            complete = False
            issues.append(dict(code="SEARCH_LIMIT", detail="Budget atteint, implantation non tranchée"))
        if complete and first is None:
            issues.append(dict(code="NO_BUILD", detail="Aucune première tranche compatible avec les accès"))
        elif complete and solution is None:
            issues.append(dict(code="NO_EXTENSION", detail="Aucune première tranche ne laisse de place accessible pour la suite"))
    return finish(plan["name"], issues, complete=complete, states=states, work=work,
                  buildable_cells=len(free), required_cells=required, rejected=dict(rejects),
                  current_possible=True if first else (False if complete else None),
                  expandable=bool(solution) if complete else None,
                  first=first, layout=solution)


def render(r):
    lines = [f"{r['buildable_cells']} cases constructibles • {r['states']} poses essayées"]
    if r["layout"]:
        for key, building in r["layout"]["buildings"].items():
            lines.append(f"{key} • {building['at']} • {building['rotation']}° • entrées {building['entrances']}")
    elif r["first"]:
        lines.append("Une première tranche est possible. Vérifier la réserve avant de construire.")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
