"""Vérifier des parcours sur une grille orthogonale. Voir references/grille.md."""
import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path
from string import ascii_lowercase, ascii_uppercase

from audit import check, fields, named, unique

DIRECTIONS = {">": (1, 0), "v": (0, 1), "<": (-1, 0), "^": (0, -1)}
MARKERS = set(ascii_lowercase) - {"v"}
DOORS = set(ascii_uppercase) - {"S", "E", "X"}
SYMBOLS = MARKERS | DOORS | set(DIRECTIONS) | set(".#XSE")
LIMIT = 150_000


def validate(plan):
    fields(plan, "name rows body objectives", "doors exit_needs min_steps", "Grille")
    check(named(plan["name"]), "Nom requis")
    rows = plan["rows"]
    check(isinstance(rows, list) and rows and all(isinstance(s, str) and s for s in rows),
          "rows doit contenir au moins une ligne de texte non vide")
    check(len(rows) * len(rows[0]) <= LIMIT and all(len(s) == len(rows[0]) for s in rows),
          f"Grille rectangulaire requise, au plus {LIMIT} cases")
    body = plan["body"]
    check(isinstance(body, list) and len(body) == 2 and
          all(type(v) is int and v > 0 for v in body) and body[0] * body[1] <= 256,
          "body doit contenir une largeur et une hauteur entières positives, 256 cases maximum")
    check(type(plan.get("min_steps", 0)) is int and plan.get("min_steps", 0) >= 0,
          "min_steps doit être un entier positif ou nul")

    points, gates = {}, set()
    for y, row in enumerate(rows):
        for x, tile in enumerate(row):
            check(tile in SYMBOLS, f"Symbole inconnu {tile!r} en ({x}, {y})")
            if tile in MARKERS or tile in "SE":
                check(tile not in points, f"Point répété • {tile}")
                points[tile] = (x, y)
            elif tile in DOORS:
                gates.add(tile)
    check("S" in points and "E" in points, "Un départ S et une sortie E sont requis")
    doors = plan.get("doors", {})
    check(isinstance(doors, dict) and gates == set(doors),
          f"Déclarer exactement les portes présentes • {sorted(gates)}")
    bits = {k: 1 << i for i, k in enumerate(sorted(MARKERS.intersection(points)))}

    def mask(names, label):
        check(isinstance(names, list) and all(isinstance(k, str) and k in bits for k in names)
              and len(set(names)) == len(names), f"Points inconnus ou répétés • {label}")
        return sum(bits[k] for k in names)

    gates = {k: mask(v, k) for k, v in doors.items()}
    check(all(gates.values()), "Chaque porte doit avoir au moins un prérequis")
    return (points, bits, gates, mask(plan["objectives"], "objectives"),
            mask(plan.get("exit_needs", []), "exit_needs"))


def solve(rows, body, model, *, optimistic=False, ignore_props=False, diagnose=False):
    """Explorer les états (position de l’ancre, masque des points activés)."""
    points, bits, gates, required, exit_needs = model
    w, h = body
    start, end = points["S"], points["E"]
    obstacles = "#" if ignore_props else "#X"
    cache = {}

    def footprint(x, y):
        if x < 0 or y < 0 or x + w > len(rows[0]) or y + h > len(rows):
            return -1
        if (x, y) not in cache:
            blockers = 0
            for line in rows[y:y+h]:
                for tile in line[x:x+w]:
                    if tile in obstacles:
                        cache[x, y] = -1
                        return -1
                    if not optimistic:
                        blockers |= gates.get(tile, 0)
            cache[x, y] = blockers
        return cache[x, y]

    initial = (*start, 0)
    parent = {}
    queue = deque()
    reverse = defaultdict(list)
    terminal = set()
    start_clear = footprint(*start) == 0
    if start_clear:
        queue.append(initial)
        parent[initial] = None
    fastest = legal = bypass = None
    visited = 0
    bypassed = 0
    while queue:
        s = queue.popleft()
        x, y, seen = s
        visited |= seen
        if (x, y) == end and (optimistic or not exit_needs & ~seen):
            terminal.add(s)
            fastest = fastest or s
            missing = required & ~seen
            if optimistic or not missing:
                legal = legal or s
                if not diagnose:
                    break
            else:
                bypass = bypass or s
                bypassed |= missing
            # Un déclencheur de sortie actif arrête immédiatement la partie.
            continue
        arrow = DIRECTIONS.get(rows[y][x])
        for dx, dy in ([arrow] if arrow else DIRECTIONS.values()):
            a, b = x + dx, y + dy
            if footprint(a, b) & ~seen:
                continue
            flags = 0 if optimistic else seen | bits.get(rows[b][a], 0)
            nxt = (a, b, flags)
            if diagnose:
                reverse[nxt].append(s)
            if nxt not in parent:
                check(len(parent) < LIMIT, f"Plus de {LIMIT} états. Découper la carte par secteurs.")
                parent[nxt] = s
                queue.append(nxt)

    def labels(mask):
        return [k for k, bit in bits.items() if mask & bit]

    def path(state):
        if state is None:
            return None
        nodes = []
        while state is not None:
            nodes.append(state)
            state = parent[state]
        nodes.reverse()
        points_on_route, pickups = [], []
        for i, (x, y, mask) in enumerate(nodes):
            change = i and mask != nodes[i - 1][2]
            if change:
                pickups.append(rows[y][x])
            if (not i or i == len(nodes) - 1 or change or
                    (x - nodes[i-1][0], y - nodes[i-1][1]) !=
                    (nodes[i+1][0] - x, nodes[i+1][1] - y)):
                points_on_route.append([x, y])
        return {"steps": len(nodes) - 1, "path": points_on_route, "collected": pickups}

    if not diagnose:
        return path(legal)
    issues = []

    def report(code, detail):
        issues.append({"code": code, "detail": detail})

    if not start_clear:
        report("SPAWN_BLOCKED", f"Gabarit bloqué au départ {start}")
    if footprint(*end) == -1:
        report("EXIT_BLOCKED", f"Gabarit bloqué à la sortie {end}")
    if fastest is None:
        report("NO_EXIT", "Aucun accès au déclencheur de fin actif")
    elif not legal:
        report("NO_LEGAL_ROUTE", "Impossible de finir avec tous les objectifs")
    if bypass:
        report("BYPASS", f"Objectifs contournables sur au moins un trajet • {labels(bypassed)}")
    unreachable = labels(~visited)
    if unreachable:
        report("UNREACHABLE", f"Points jamais activés depuis le départ • {unreachable}")
    if terminal:
        good = set(terminal)
        stack = list(terminal)
        while stack:
            for prev in reverse.get(stack.pop(), ()):
                if prev not in good:
                    good.add(prev)
                    stack.append(prev)
        if len(parent) != len(good):
            lock = next(k for k in parent if k not in good)
            report("SOFTLOCK", f"État sans fin accessible en {lock[:2]} avec {labels(lock[2])}")
    return dict(issues=issues, states=len(parent), fastest=path(fastest), legal=path(legal),
                bypass=path(bypass), unreachable=unreachable)


def audit(plan):
    model = validate(plan)
    rows, body = plan["rows"], plan["body"]
    result = solve(rows, body, model, diagnose=True)
    result["optimistic"] = solve(rows, body, model, optimistic=True)
    issues = result["issues"]
    if not result["legal"]:
        if body != [1, 1]:
            thin = solve(rows, [1, 1], model)
            if thin:
                result["smaller_body"] = thin
                issues.append({"code": "NARROW", "detail": "Une empreinte 1 × 1 rétablit le parcours"})
        if any("X" in row for row in rows):
            empty = solve(rows, body, model, ignore_props=True)
            if empty:
                result["without_props"] = empty
                issues.append({"code": "PROP_BLOCK", "detail": "Le retrait global des X rétablit le parcours"})
    elif result["legal"]["steps"] < plan.get("min_steps", 0):
        issues.append({"code": "SHORT", "detail": f"Trajet complet sous {plan['min_steps']} pas"})
    return dict(name=plan["name"], status="review" if issues else "within_model", **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique))
    except (OSError, ValueError, OverflowError, RecursionError) as err:
        print(f"Plan invalide • {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['name']} • {result['states']} états accessibles")
        for key in ("optimistic", "fastest", "legal", "bypass", "smaller_body", "without_props"):
            route = result.get(key)
            if route:
                print(f"{key} • {route['steps']} pas • {route['path']}")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
        if not result["issues"]:
            print("Parcours dans les limites déclarées. Vérifier en jeu.")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
