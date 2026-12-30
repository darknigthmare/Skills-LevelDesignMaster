"""Composer du mobilier par groupes d’usage, en gardant les postes et les accès praticables."""

from collections import Counter, namedtuple
from itertools import product
from math import prod
from random import Random

from audit import check, fields, named
from design_cli import finish, integer, run


ANGLES = (0, 90, 180, 270)
Slot = namedtuple("Slot", "at yaw floor use reserve")


def turn(point, angle):
    x, y = point
    return ((x, y), (-y, x), (-x, -y), (y, -x))[angle // 90]


def move(origin, point, angle):
    x, y = turn(point, angle)
    return origin[0]+x, origin[1]+y


def quota(value, key, limit):
    check(isinstance(value, list) and len(value) == 3, f"Trois quantités pour {key}")
    for n in value:
        integer(n, key, 0, limit)
    check(value[0] <= value[1] <= value[2], f"Minimum, cible et plafond incohérents • {key}")


def prepare(key, spec):
    fields(spec, "quota props", "wall use_x rotations", key)
    quota(spec["quota"], key, 32)
    props = spec["props"]
    check(isinstance(props, dict) and "base" in props and len(props) <= 24 and all(map(named, props)),
          f"Décrire le meuble base et ses accessoires • {key}")
    angles = spec.get("rotations", list(ANGLES))
    check(isinstance(angles, list) and 1 <= len(angles) <= 4 and
          all(type(a) is int and a in ANGLES for a in angles) and len(set(angles)) == len(angles),
          f"Quarts de tour distincts requis • {key}")
    check(type(spec.get("wall", False)) is bool, f"wall doit être booléen • {key}")
    shapes, floor, top = {}, set(), set()
    for item, p in props.items():
        fields(p, "at kind size", "on yaw_deg", item)
        check(named(p["kind"]), f"Nature du meuble manquante • {item}")
        for label, low, high in (("at", -32, 32), ("size", 1, 16)):
            pair = p[label]
            check(isinstance(pair, list) and len(pair) == 2, f"Paire de coordonnées pour {label}")
            for v in pair:
                integer(v, item, low, high)
        yaw = p.get("yaw_deg", 0)
        check(type(yaw) is int and yaw in ANGLES, f"Orientation invalide • {item}")
        if item == "base":
            check("on" not in p and p["at"] == [0, 0] and yaw == 0, "Base au sol en [0, 0], de face")
        if "on" in p:
            check(named(p["on"]) and p["on"] in props and isinstance(props[p["on"]], dict)
                  and "on" not in props[p["on"]], f"Support au sol requis • {item}")
        w, d = p["size"]
        cells = {move(p["at"], (x, -y), yaw) for x in range(w) for y in range(d)}
        layer = top if "on" in p else floor
        check(not cells & layer, f"Superposition dans la recette • {item}")
        layer.update(cells)
        shapes[item] = cells
    for item, p in props.items():
        if "on" in p:
            check(shapes[item] <= shapes[p["on"]], f"Accessoire hors du support • {item}")
    w, d = props["base"]["size"]
    use = (integer(spec.get("use_x", 0), key, 0, w-1), 1)
    check(use not in floor, f"Poste d’usage bloqué dans la recette • {key}")
    back = [(x, -d) for x in range(w)] if spec.get("wall") else []
    return dict(shapes=shapes, floor=floor, use=use, back=back, angles=angles)


def validate(plan):
    fields(plan, "name grid recipes", "total min_gap seed max_states", "Mobilier")
    grid, specs = plan["grid"], plan["recipes"]
    check(named(plan["name"]) and isinstance(grid, list) and 1 <= len(grid) <= 128 and
          all(isinstance(r, str) and 1 <= len(r) == len(grid[0]) <= 128 and
              set(r) <= set("#.=D") for r in grid), "Nom et grille rectangulaire requis")
    check(len(grid)*len(grid[0]) <= 4096 and any("D" in r for r in grid), "Prévoir un accès D et au plus 4 096 cases")
    check(isinstance(specs, dict) and 1 <= len(specs) <= 12 and all(map(named, specs)),
          "Une à douze recettes nommées")
    if "total" in plan:
        quota(plan["total"], "total", 1024)
    integer(plan.get("min_gap", 1), "min_gap", 1, 16)
    integer(plan.get("seed", 0), "seed")
    integer(plan.get("max_states", 25000), "max_states", 1, 100000)
    recipes = {key: prepare(key, specs[key]) for key in sorted(specs)}
    bounds = [p["quota"] for p in specs.values()]
    check(sum(hi for _, _, hi in bounds) <= 64 and prod(hi-lo+1 for lo, _, hi in bounds) <= 50000,
          "Découper le mobilier en secteurs ou réduire les fourchettes")
    cells = sum(row.count(".") for row in grid)
    check(cells * sum(len(r["angles"]) for r in recipes.values()) <= 60000 and
          cells * sum(len(r["angles"])*len(r["floor"]) for r in recipes.values()) <= 2000000,
          "Réduire la zone ou limiter les orientations")
    return recipes


class Room:
    """Un bit par case. Les bords sont exclus des déplacements qui changeraient de ligne."""

    def __init__(self, grid):
        self.width = w = len(grid[0])
        self.free, self.walls = set(), set()
        self.reservations = {}
        self.open = self.required = self.left = self.right = self.door = 0
        for y, row in enumerate(grid):
            self.left |= 1 << (y*w)
            self.right |= 1 << (y*w+w-1)
            for x, cell in enumerate(row):
                mask = self.bit((x, y))
                if cell == "#":
                    self.walls.add((x, y))
                    continue
                self.open |= mask
                if cell == ".":
                    self.free.add((x, y))
                else:
                    self.required |= mask
                    if cell == "D" and not self.door:
                        self.door = mask

    def bit(self, point):
        return 1 << (point[0]+point[1]*self.width)

    def connected(self, blocked, needed):
        available = self.open & ~blocked
        seen = front = self.door
        while needed & ~seen and front:
            front = ((front >> self.width) | (front << self.width) |
                     ((front & ~self.left) >> 1) | ((front & ~self.right) << 1)) & available & ~seen
            seen |= front
        return not (needed & ~seen)

    def slots(self, recipe, gap):
        for yaw in recipe["angles"]:
            for at in sorted(self.free):
                use = move(at, recipe["use"], yaw)
                if use not in self.free:
                    continue
                if not all(move(at, p, yaw) in self.walls for p in recipe["back"]):
                    continue
                floor = {move(at, p, yaw) for p in recipe["floor"]}
                if not floor <= self.free:
                    continue
                if (use, gap) not in self.reservations:
                    x, y = use
                    self.reservations[use, gap] = sum(
                        self.bit((x+i, y+j)) for i in range(1-gap, gap)
                        for j in range(1-gap+abs(i), gap-abs(i)) if (x+i, y+j) in self.free)
                yield Slot(at, yaw, sum(map(self.bit, floor)), self.bit(use), self.reservations[use, gap])


def quantities(plan, recipes, options, available):
    """Classer les effectifs avant la recherche pour prouver l’optimalité dès la première réussite."""
    specs = plan["recipes"]
    lo, target, hi = plan.get("total", (0, None, 1024))
    choices = []
    for key in recipes:
        low, _, high = specs[key]["quota"]
        choices.append(range(low, min(high, len(options[key]))+1))
    for values in product(*choices):
        counts = dict(zip(recipes, values))
        if sum(n*(len(recipes[k]["floor"])+1) for k, n in counts.items()) > available:
            continue
        size = sum(n*len(specs[k]["props"]) for k, n in counts.items())
        if lo <= size <= hi:
            diff = sum(abs(n-specs[k]["quota"][1]) for k, n in counts.items())
            yield (abs(size-target) if target is not None else 0, diff, values)


class BudgetReached(Exception):
    pass


def search(plan, recipes, room, options, rejected):
    budget = plan.get("max_states", 25000)
    selected, states = [], 0

    def charge():
        nonlocal states
        if states >= budget:
            raise BudgetReached
        states += 1

    def visit(i, start, blocked, use, reserve):
        if i == len(order):
            return True
        key = order[i]
        same = order[i:].count(key)
        for j in range(start, len(options[key])-same+1):
            charge()
            candidate = options[key][j]
            if candidate.floor & (blocked | use) or candidate.use & blocked:
                rejected["occupied"] += 1
                continue
            if candidate.use & reserve:
                rejected["spacing"] += 1
                continue
            occupied = blocked | candidate.floor
            required = use | candidate.use
            # Ajouter du mobilier ne pourra jamais rouvrir un accès perdu.
            if not room.connected(occupied, room.required | required):
                rejected["access"] += 1
                continue
            selected.append((key, candidate))
            if visit(i+1, j+1 if same > 1 else 0, occupied, required, reserve | candidate.reserve):
                return True
            selected.pop()
        return False

    keys = sorted(recipes, key=lambda k: (len(options[k]), k))
    try:
        for _, diff, values in sorted(quantities(plan, recipes, options, len(room.free))):
            charge()
            counts = dict(zip(recipes, values))
            order = [key for key in keys for _ in range(counts[key])]
            if visit(0, 0, 0, 0, 0):
                return selected, states, True, diff
    except BudgetReached:
        return [], states, None, None
    return [], states, False, None


def audit(plan):
    recipes = validate(plan)
    room = Room(plan["grid"])
    rejected, issues, states, diff, selected = Counter(), [], 0, None, []
    options = {}
    if not room.connected(0, room.required):
        feasible = False
        issues.append(dict(code="FURNITURE_ACCESS", detail="Portes ou passages déjà disjoints avant implantation"))
    else:
        rng = Random(plan.get("seed", 0))
        for key, r in recipes.items():
            options[key] = list(room.slots(r, plan.get("min_gap", 1)))
            rng.shuffle(options[key])
        selected, states, feasible, diff = search(plan, recipes, room, options, rejected)
        if feasible is None:
            issues.append(dict(code="SEARCH_LIMIT", detail=f"Recherche interrompue après {states} essais"))
        elif not feasible:
            issues.append(dict(code="NO_FURNITURE", detail="Aucune implantation conforme aux accès et aux quantités"))
    grid = [list(row) for row in plan["grid"]]
    counts = dict.fromkeys(recipes, 0)
    groups, placements = [], []
    for i, (key, slot) in enumerate(selected, 1):
        counts[key] += 1
        gid = f"g{i}"
        r, spec = recipes[key], plan["recipes"][key]
        groups.append(dict(id=gid, recipe=key, at=list(slot.at), yaw_deg=slot.yaw,
                           use=list(move(slot.at, r["use"], slot.yaw))))
        for item, p in sorted(spec["props"].items(), key=lambda kv: ("on" in kv[1], kv[0])):
            cells = sorted(move(slot.at, pt, slot.yaw) for pt in r["shapes"][item])
            if "on" not in p:
                for x, y in cells:
                    grid[y][x] = "F"
            placements.append(dict(id=gid+"."+item, group=gid, kind=p["kind"],
                                   at=list(move(slot.at, p["at"], slot.yaw)),
                                   yaw_deg=(slot.yaw+p.get("yaw_deg", 0)) % 360,
                                   on=gid+"."+p["on"] if "on" in p else None,
                                   cells=[list(pt) for pt in cells]))
    return finish(plan["name"], issues, grid=["".join(row) for row in grid], placements=placements,
                  groups=groups, counts=counts, states=states, complete=feasible is not None,
                  feasible=feasible, shortfall=diff, rejected=dict(rejected),
                  options={k: len(v) for k, v in options.items()})


def render(r):
    if r["feasible"] is None:
        return "Budget épuisé • faisabilité inconnue"
    if not r["feasible"]:
        return "Aucune proposition • revoir les accès et les supports"
    return (f"{len(r['groups'])} postes • {len(r['placements'])} objets • écart aux cibles "
            f"de groupes {r['shortfall']}\n" + "\n".join(r["grid"]))


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
