"""Prévisualiser une implantation plane en SVG, en boîtes métriques ou en OBJ statique."""

from collections import defaultdict
from html import escape
import re

from audit import check, named


def rectangles(cells):
    """Fusionner les plages horizontales identiques de lignes consécutives."""
    rows = defaultdict(list)
    for x, y in cells:
        rows[y].append(x)
    active = {}
    for y in sorted(rows):
        ranges = []
        for x in sorted(rows[y]):
            if ranges and ranges[-1][1] == x:
                ranges[-1][1] += 1
            else:
                ranges.append([x, x+1])
        next_row = {}
        for left, right in ranges:
            key = left, right
            if key in active and active[key][3] == y:
                rect = active.pop(key)
                rect[3] += 1
            else:
                rect = [left, y, right, y+1]
            next_row[key] = rect
        yield from active.values()
        active = next_row
    yield from active.values()


def build(r):
    """Conserver les cases de grille et donner les coordonnées physiques en mètres."""
    check(isinstance(r, dict) and named(r.get("name")), "Nom de maquette requis")
    grid, cell = r.get("grid"), r.get("cell_m")
    check(isinstance(grid, list) and grid and isinstance(grid[0], str) and grid[0]
          and len(grid)*len(grid[0]) <= 262144 and all(isinstance(row, str)
          and len(row) == len(grid[0]) and set(row) <= set("#F.=D") for row in grid), "Grille invalide")
    check(type(cell) in (int, float) and 1e-6 <= cell <= 1e6, "Échelle de maquette invalide")
    w, h = len(grid[0]), len(grid)
    floor = {(x, y) for y, row in enumerate(grid) for x, char in enumerate(row) if char != "#"}
    walls = {(x, y) for y, row in enumerate(grid) for x, char in enumerate(row) if char == "#"
             and any((p, q) in floor for p in (x-1, x, x+1) for q in (y-1, y, y+1))}
    footprint = {(x, y) for x, y in floor if grid[y][x] == "F"}

    def point(at, label):
        check(isinstance(at, list) and len(at) == 2 and all(type(n) is int for n in at)
              and tuple(at) in floor, f"Case hors du sol • {label}")
        return tuple(at)

    def position(at, top=0):
        x, y = at
        return [(x+.5)*cell, top, (y+.5)*cell]

    volumes = []

    def boxes(kind, cells, bottom, height, owner=None):
        ids = []
        for x0, z0, x1, z1 in rectangles(cells):
            ident = f"{kind}_{len(volumes):05d}"
            center = [(x0+x1)*cell/2, bottom+height/2, (z0+z1)*cell/2]
            size = [(x1-x0)*cell, height, (z1-z0)*cell]
            volume = dict(id=ident, kind=kind, center=center, size=size)
            if owner is not None:
                volume["prop"] = owner
            volumes.append(volume)
            ids.append(ident)
        return ids

    boxes("floor", floor, -.12, .12)
    boxes("wall", walls, 0, 3)
    props, shapes, occupied, top = [], {}, set(), set()
    keys, locks = r.get("keys", {}), r.get("locks", [])
    check(isinstance(keys, dict) and all(map(named, keys)) and isinstance(locks, list),
          "Objectifs et accès invalides")
    for field in ("props", "enemies"):
        records = r.get(field, [])
        check(isinstance(records, list) and all(isinstance(o, dict) and named(o.get("id"))
              and type(o.get("yaw_deg")) in (int, float) and 0 <= o["yaw_deg"] < 360
              for o in records) and len({o["id"] for o in records}) == len(records),
              f"Identifiants ou orientations invalides • {field}")
    for item in sorted(r.get("props", []), key=lambda o: o.get("on") is not None):
        key, on, cells = item["id"], item.get("on"), item.get("cells")
        check(named(item.get("kind")) and named(item.get("group")) and isinstance(cells, list)
              and cells, f"Description du mobilier incomplète • {key}")
        shape = {point(at, key) for at in cells}
        check(len(shape) == len(cells) and point(item.get("at"), key) in shape
              and shape <= footprint, f"Empreinte incohérente • {key}")
        if on is None:
            check(occupied.isdisjoint(shape), f"Meubles superposés • {key}")
            occupied.update(shape)
            shapes[key] = shape
            refs = boxes("prop", shape, 0, .9, key)
        else:
            check(named(on) and on in shapes and shape <= shapes[on] and top.isdisjoint(shape),
                  f"Objet en dehors du support ou superposé • {key}")
            top.update(shape)
            refs = boxes("attachment", shape, .9, .2, key)
        props.append(dict(item, volumes=refs, position=position(item["at"], 0 if on is None else .9)))
    boxes("prop", footprint-occupied, 0, .9)

    markers, access = [], []

    def marker(kind, key, at, **more):
        point(at, key)
        markers.append(dict(kind=kind, id=key, at=at, position=position(at), **more))

    for field in ("start", "exit"):
        marker(field, field, r.get(field))
    for key, item in keys.items():
        check(isinstance(item, dict) and type(item.get("use_ms")) is int and item["use_ms"] >= 0,
              f"Objectif invalide • {key}")
        marker("key", key, item.get("at"), use_ms=item["use_ms"])
    for actor in r.get("enemies", []):
        check(named(actor.get("role")), "Rôle de l’adversaire requis")
        marker("enemy", actor["id"], actor.get("at"), role=actor["role"], yaw_deg=actor["yaw_deg"])
    guards = defaultdict(set)
    for lock in locks:
        check(isinstance(lock, dict) and isinstance(lock.get("needs"), list)
              and all(named(k) and k in keys for k in lock["needs"]), "Accès conditionnel invalide")
        guards[point(lock.get("at"), "accès")].update(lock["needs"])
    for at, needs in guards.items():
        if needs:
            access.append(dict(at=list(at), position=position(at), needs=sorted(needs)))
    return dict(name=r["name"], unit="m", cell_m=cell, grid_size=[w, h], up="Y", volumes=volumes,
                props=props, markers=markers, locks=access)


def obj(geom):
    """Boîtes fermées, six faces orientées vers l’extérieur et un objet par volume."""
    lines = ["# Blockout | metres | +Y up | +Z down the plan", "s off"]
    faces = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5))
    for i, box in enumerate(geom["volumes"]):
        check(re.fullmatch(r"[a-z]+_[0-9]+", box["id"]), "Nom de volume invalide")
        lines.append("o " + box["id"])
        x, y, z = box["center"]
        a, b, c = (s/2 for s in box["size"])
        for depth in (z-c, z+c):
            for u, v in ((x-a, y-b), (x+a, y-b), (x+a, y+b), (x-a, y+b)):
                lines.append(f"v {u:.15g} {v:.15g} {depth:.15g}")
        for face in faces:
            lines.append("f " + " ".join(str(i*8+j+1) for j in face))
    return "\n".join(lines)+"\n"


def label(text):
    return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "�", text))


def svg(r):
    """Plan vectoriel sans script ni dépendance externe, en coordonnées de grille."""
    geom = build(r)
    w, h = geom["grid_size"]
    name = label(geom["name"])
    cell = geom["cell_m"]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{name}">',
             f'<title>{name}</title><desc>Départ vert, sortie blanche, trajet turquoise, objectifs et verrous '
             f'jaunes, mobilier terre cuite, accessoires clairs et adversaires rouges. Une case vaut {cell:g} m.</desc>',
             '<rect width="100%" height="100%" fill="#0e252c"/>']
    palette = dict(floor="#294b53", wall="#799595", prop="#cd8862")
    for box in geom["volumes"]:
        x, _, z = box["center"]
        dx, _, dz = box["size"]
        if box["kind"] == "attachment":
            parts.append(f'<circle cx="{x/cell:g}" cy="{z/cell:g}" r=".22" fill="#fff2cd">'
                         f'<title>{label(box["prop"])}</title></circle>')
        else:
            title = '<title>'+label(box["prop"])+'</title>' if "prop" in box else ""
            parts.append(f'<rect x="{round((x-dx/2)/cell)}" y="{round((z-dz/2)/cell)}" '
                         f'width="{round(dx/cell)}" height="{round(dz/cell)}" '
                         f'fill="{palette[box["kind"]]}">{title}</rect>')
    route = r.get("fastest")
    if route is not None:
        check(isinstance(route, dict) and isinstance(route.get("path"), list), "Tracé invalide")
        points = []
        for p in route["path"]:
            check(isinstance(p, list) and len(p) == 2 and all(type(n) is int for n in p)
                  and 0 <= p[0] < w and 0 <= p[1] < h, "Point de trajet invalide")
            points.append(f"{p[0]+.5},{p[1]+.5}")
        if len(points) > 1:
            parts.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="#4eeada" '
                         'stroke-width=".25" stroke-linejoin="round" stroke-linecap="round"/>')

    def symbol(item, title, body):
        x, z = item["at"]
        parts.append(f'<g transform="translate({x+.5} {z+.5})"><title>{label(title)}</title>{body}</g>')

    number = 0
    for item in geom["markers"]:
        kind = item["kind"]
        if kind == "key":
            number += 1
            symbol(item, f'{number} • {item["id"]}',
                   '<circle r=".69" fill="#ffdf78" stroke="#172c32" stroke-width=".1"/>'
                   f'<text text-anchor="middle" y=".3" font-family="sans-serif" font-size=".85" '
                   f'font-weight="bold" fill="#182f36">{number}</text>')
        elif kind == "enemy":
            symbol(item, item["role"]+" • "+item["id"],
                   f'<path transform="rotate({item["yaw_deg"]})" d="M.77 0 L-.53 -.59 L-.32 0 L-.53 .59 Z" '
                   'fill="#ff7969" stroke="#451f23" stroke-width=".09"/>')
        elif kind == "start":
            symbol(item, "Départ", '<circle r=".59" fill="#69ed9f" stroke="#0c3832" stroke-width=".14"/>')
        elif kind == "exit":
            symbol(item, "Sortie", '<path d="M-.3 .64 V-.67 H.62 L.32 -.3 L.62 .05 H-.3" '
                   'fill="#fff" stroke="#fff" stroke-width=".13"/>')
    for lock in geom["locks"]:
        symbol(lock, "Exige • "+", ".join(lock["needs"]),
               '<path d="M-.23 0 V-.22 A.23 .23 0 0 1 .23 -.22 V0" stroke="#ffe17d" fill="none" '
               'stroke-width=".15"/><rect x="-.39" y="-.1" width=".78" height=".55" rx=".1" fill="#ffca48" '
               'stroke="#533e1e" stroke-width=".06"/>')
    return "".join(parts)+"</svg>"
