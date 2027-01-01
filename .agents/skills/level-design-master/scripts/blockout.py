"""Assembler les salles et tester les raccourcis avant l’export du niveau."""

from collections import deque
from math import ceil, cos, radians, sin, hypot
from audit import check, fields, named, number
from design_cli import finish, integer, run
import defenders
import furniture
import lockroute


def point(v, w, h, label):
    check(isinstance(v, list) and len(v) == 2 and all(type(n) is int for n in v)
          and 0 <= v[0] < w and 0 <= v[1] < h, f"Position invalide • {label}")
    return tuple(v)


def validate(spec):
    fields(spec, "name size cell_m rooms links start exit goals required targets", "styles squads seed", "Maquette")
    check(named(spec["name"]), "Nom requis")
    w, h = point(spec["size"], 42, 42, "size")
    check(min(w,h) >= 9 and w%2 and h%2, "Dimensions impaires de 9 à 41 cases")
    check(.05 <= number(spec["cell_m"], "cell_m") <= 100, "Échelle incohérente")
    integer(spec.get("seed", 0), "seed", 0, 999999900)
    t = spec["targets"]
    fields(t, "step_ms rush_step_ms min_ms rush_min_ms", "max_ms min_steps max_repeat_pct stealth", "Cibles")
    check(type(t.get("stealth",False)) is bool, "stealth doit être un booléen")
    integer(t["step_ms"], "step_ms", 1, 60000)
    integer(t["rush_step_ms"], "rush_step_ms", 1, t["step_ms"])
    integer(t["min_ms"], "min_ms")
    integer(t["rush_min_ms"], "rush_min_ms", 0, t["min_ms"])
    integer(t.get("max_ms", 10**9), "max_ms", t["min_ms"])
    integer(t.get("min_steps", 0), "min_steps")
    check(number(t.get("max_repeat_pct", 100), "max_repeat_pct") <= 100, "Pourcentage invalide")
    for k in ("rooms", "goals", "styles", "squads"):
        d = spec.get(k, {})
        check(isinstance(d, dict) and all(map(named, d)), "Dictionnaire nommé requis • "+k)
    rooms, goals, need = spec["rooms"], spec["goals"], spec["required"]
    check(2 <= len(rooms) <= 32 and len(goals) <= 12, "De 2 à 32 salles et 12 objectifs maximum")
    check(all(named(spec[k]) and spec[k] in rooms for k in ("start","exit"))
          and spec["start"] != spec["exit"], "Salles de départ et de sortie distinctes")
    check(isinstance(need, list) and all(named(k) and k in goals for k in need)
          and len(set(need)) == len(need), "Objectifs requis inconnus ou répétés")
    positions = {}
    for key, room in rooms.items():
        fields(room, "pos label shape purpose", "style watch map_board", key)
        check(type(room.get("map_board",False)) is bool, "map_board doit être un booléen")
        check(named(room["label"]) and named(room["purpose"]) and
              room["shape"] in ("hall","cross","pillars","cut","bays"), "Salle invalide • "+key)
        loc = point(room["pos"], 16, 16, key)
        check(loc not in positions.values(), "Superposition de salles")
        positions[key] = loc
        if "style" in room:
            check(named(room["style"]) and room["style"] in spec.get("styles", {}), "Mobilier inconnu")
        if "watch" in room:
            watch = room["watch"]
            fields(watch, "from to squad", "", key)
            check(named(watch["squad"]) and watch["squad"] in spec.get("squads", {}), "Escouade inconnue")
    for style in spec.get("styles", {}).values():
        fields(style, "recipes", "total min_gap max_states", "Mobilier")
    for squad in spec.get("squads", {}).values():
        fields(squad, "roles budget max_pressure safe_steps min_spacing",
               "min_first_gap min_exposed max_states", "Escouade")
    width = (max(p[0] for p in positions.values())+1)*w
    height = (max(p[1] for p in positions.values())+1)*h
    check(width*height <= 65000, "Découper la carte en secteurs de 65 000 cases")
    ports = {key:{} for key in rooms}
    links = spec["links"]
    check(isinstance(links, list) and 1 <= len(links) <= 56, "Liaisons absentes ou trop nombreuses")
    for link in links:
        fields(link, "a b", "needs alternative", "Liaison")
        a, b = link["a"], link["b"]
        check(all(named(k) and k in rooms for k in (a,b)) and b not in ports[a], "Liaison inconnue ou répétée")
        dx, dy = (v-u for u,v in zip(positions[a],positions[b]))
        check(abs(dx)+abs(dy) == 1, "Les salles reliées doivent partager un côté")
        ports[a][b] = ((1+dx)*(w//2), (1+dy)*(h//2))
        ports[b][a] = ((1-dx)*(w//2), (1-dy)*(h//2))
        keys = link.get("needs", [])
        check(isinstance(keys, list) and all(named(k) and k in goals for k in keys) and
              len(set(keys)) == len(keys), "Condition d’ouverture invalide")
        check(type(link.get("alternative", False)) is bool, "alternative doit être un booléen")
    check(all(ports.values()), "Une pièce ne possède aucune entrée")
    check(sum(bool(l.get("needs")) for l in links)+len(goals) <= 62 and
          sum(l.get("alternative",False) for l in links) <= 8, "Trop de verrous ou d’essais alternatifs")
    reserved = {(spec[k], (w//2,h//2)) for k in ("start","exit")}
    for key, g in goals.items():
        fields(g, "room at use_ms", "", key)
        check(named(g["room"]) and g["room"] in rooms, "Salle d’objectif inconnue")
        loc = point(g["at"], w-1, h-1, key)
        check(min(loc) >= 1 and (g["room"],loc) not in reserved, "Objectif en conflit • "+key)
        reserved.add((g["room"],loc))
        integer(g["use_ms"], key, 0, 3600000)
    return w,h,width,height,ports


def path(grid, start, end):
    queue, prev = deque([start]), {start: None}
    while queue:
        x,y = queue.popleft()
        if (x,y) == end:
            trace = []
            while end is not None:
                trace.append(list(end))
                end = prev[end]
            return trace[::-1]
        for a,b in ((x+1,y),(x,y+1),(x-1,y),(x,y-1)):
            if (0 <= b < len(grid) and 0 <= a < len(grid[0]) and grid[b][a] not in "#F" and
                    (a,b) not in prev):
                prev[a,b] = x,y
                queue.append((a,b))
    raise ValueError("Passage impossible entre la porte et le repère")


def shell(w,h,shape):
    def solid(i,j):
        x,y = min(i,w-1-i), min(j,h-1-j)
        if not x or not y:
            return True
        if shape == "cut":
            return x+y < min(w,h)//2
        if shape == "cross":
            return x < w//3 and y < h//3
        if shape == "pillars":
            return x == w//4 and y in (h//4,h//4+1)
        if shape == "bays":
            return x in (w//4,w//4+1) and y < h//3
        return False
    return [["#" if solid(x,y) else "." for x in range(w)] for y in range(h)]


def exposure(grid, squad, placements):
    occupied = {tuple(p["at"]) for p in placements}
    for p in placements:
        x,y = p["at"]
        role, angle = squad["roles"][p["role"]], radians(p["yaw_deg"])
        threshold = cos(radians(role["fov_deg"]/2))
        cells = []
        for j,row in enumerate(grid):
            for i,value in enumerate(row):
                d = hypot(i-x,j-y)
                if value in "#F" or d > role["range"] or not d:
                    continue
                if ((i-x)*cos(angle)+(j-y)*sin(angle))/d < threshold-1e-12:
                    continue
                if all(grid[v][u] not in "#F" and (u,v) not in occupied
                       for u,v in defenders.ray(p["at"],(i,j))):
                    cells.append([i,j])
        p["visible"] = cells


def concealed(plan, danger):
    """Retirer du graphe les cases surveillées, y compris les clés et serrures qui s’y trouvent."""
    blocked = {k for k,g in plan["keys"].items() if tuple(g["at"]) in danger}
    if (tuple(plan["start"]) in danger or tuple(plan["exit"]) in danger or
            blocked.intersection(plan["required"])):
        return None, True
    walls = set(danger)
    for lock in plan["locks"]:
        if blocked.intersection(lock["needs"]):
            walls.add(tuple(lock["at"]))
    test = dict(plan, keys={k:g for k,g in plan["keys"].items() if k not in blocked},
                locks=[l for l in plan["locks"] if tuple(l["at"]) not in walls],
                grid=["".join("#" if (x,y) in walls else c for x,c in enumerate(row))
                      for y,row in enumerate(plan["grid"])])
    result = lockroute.audit(test)
    return result["compliant"], result["complete"]


def audit(spec):
    w,h,width,height,ports = validate(spec)
    grid = [["#"]*width for _ in range(height)]
    center = w//2,h//2
    issues, props, enemies, groups, locks, sections = [], [], [], [], [], {}
    rooms = spec["rooms"]

    def at(k,p):
        a,b = rooms[k]["pos"]
        return [w*a+p[0], h*b+p[1]]

    def add(code, detail):
        issues.append(dict(code=code, detail=detail))

    keys = {k:dict(at=at(g["room"],g["at"]), use_ms=g["use_ms"]) for k,g in spec["goals"].items()}
    for i,k in enumerate(sorted(rooms)):
        room = rooms[k]
        local = shell(w,h,room["shape"])
        goals = [tuple(g["at"]) for g in spec["goals"].values() if g["room"] == k]
        for x,y in ports[k].values():
            local[y][x] = "D"
        for pos in [*ports[k].values(), *goals]:
            for x,y in path(local,center,pos):
                if local[y][x] == ".":
                    local[y][x] = "="
        section = sections[k] = dict(label=room["label"], purpose=room["purpose"], pos=room["pos"],
                                     center=at(k,center), props=0, enemies=0, map_board=room.get("map_board",False))
        local = list(map("".join, local))
        prefix = f"r{i}/"
        if "style" in room:
            furn = furniture.audit(dict(spec["styles"][room["style"]], name=k, grid=local,
                                        seed=spec.get("seed",0)+i))
            for issue in furn["issues"]:
                add(issue["code"], k+" • "+issue["detail"])
            local = furn["grid"]
            section["props"] = len(furn["placements"])
            for p in furn["placements"]:
                props.append(dict(p, id=prefix+p["id"], room=k, group=prefix+p["group"],
                                  at=at(k,p["at"]), yaw_deg=(90+p["yaw_deg"])%360,
                                  cells=[at(k,c) for c in p["cells"]], on=prefix+p["on"] if p["on"] else None))
            for group in furn["groups"]:
                x,y = group["use"]
                if local[y][x] == ".":
                    local[y] = local[y][:x]+"="+local[y][x+1:]
                groups.append(dict(group, id=prefix+group["id"], at=at(k,group["at"]), room=k,
                                   yaw_deg=(90+group["yaw_deg"])%360, use=at(k,group["use"])))
        if "watch" in room:
            watch = room["watch"]
            a,b = watch["from"],watch["to"]
            check(all(named(o) and o in ports[k] for o in (a,b)) and a != b, "Trajet surveillé invalide • "+k)
            route = path(local,ports[k][a],center)[:-1]+path(local,center,ports[k][b])
            squad = spec["squads"][watch["squad"]]
            defense = defenders.audit(dict(squad, grid=local, route=route, name=k))
            for issue in defense["issues"]:
                add(issue["code"], k+" • "+issue["detail"])
            section.update(enemies=len(defense["placements"]), peak=defense["peak_pressure"],
                           route=[at(k,c) for c in route], pressure=defense["pressure"])
            exposure(local,squad,defense["placements"])
            for p in defense["placements"]:
                enemies.append(dict(p, id=prefix+p["id"], room=k, at=at(k,p["at"]),
                                    visible=[at(k,c) for c in p["visible"]]))
        x,y = at(k,(0,0))
        for j,row in enumerate(local):
            grid[y+j][x:x+w] = row

    links = []
    for link in spec["links"]:
        a,b = link["a"],link["b"]
        cell = at(a,ports[a][b])
        links.append(dict(link, at=cell))
        if link.get("needs"):
            locks.append(dict(at=cell, needs=link["needs"]))
    t = spec["targets"]
    board = list(map("".join, grid))
    plan = dict(name=spec["name"], grid=board, start=at(spec["start"],center), exit=at(spec["exit"],center),
                locks=locks, keys=keys, required=spec["required"], step_ms=t["step_ms"], min_ms=t["min_ms"])
    result = lockroute.audit(plan)
    issues.extend(result["issues"])
    quick = lockroute.audit(dict(plan, keys={k:dict(g,use_ms=g["use_ms"]//2) for k,g in keys.items()},
                                 step_ms=t["rush_step_ms"], min_ms=t["rush_min_ms"]))
    for issue in quick["issues"]:
        if issue["code"] in ("SEARCH_LIMIT","ROUTE_SHORT"):
            add("RUSH_"+issue["code"], issue["detail"])
    fastest, rush = result["fastest"], quick["fastest"]
    missing, repeat = 0, None
    if fastest and rush:
        if fastest["time_ms"] > t.get("max_ms",10**9):
            add("LAYOUT_LONG", f"{fastest['time_ms']} ms sur le trajet optimal")
        steps = fastest["steps"]
        repeat = 100*(steps+1-len(set(map(tuple,fastest["path"]))))/steps
        if repeat > t.get("max_repeat_pct",100):
            add("LAYOUT_REPEATED", f"{repeat:.1f} % de pas sur des cases déjà visitées")
        if steps < t.get("min_steps",0):
            add("LAYOUT_SMALL", f"{steps} pas • minimum {t['min_steps']}")
        missing = max(0, t.get("min_steps",0)-steps, ceil((t["min_ms"]-fastest["time_ms"])/t["step_ms"]),
                      ceil((t["rush_min_ms"]-rush["time_ms"])/t["rush_step_ms"]))
    # Les traversées sont réversibles et les acquisitions permanentes.
    reachable = {spec["start"]}
    while True:
        acquired = {k for k,g in spec["goals"].items() if g["room"] in reachable}
        old = len(reachable)
        for link in links:
            if set(link.get("needs",[])) <= acquired and reachable.intersection([link["a"],link["b"]]):
                reachable.update((link["a"],link["b"]))
        if old == len(reachable):
            break
    for k in sorted(rooms.keys()-reachable):
        add("UNREACHED_ROOM", "Secteur inaccessible • "+k)
    alternatives = []
    for link in links:
        if not link.get("alternative"):
            continue
        x,y = link["at"]
        closed = board.copy()
        closed[y] = board[y][:x]+"#"+board[y][x+1:]
        test = lockroute.audit(dict(plan, grid=closed, locks=[l for l in locks if l["at"] != [x,y]]))
        alt = test["compliant"]
        alternatives.append(dict(link=[link["a"],link["b"]], at=[x,y], route=alt, complete=test["complete"]))
        if not test["complete"]:
            add("ALT_LIMIT", f"Recherche incomplète sans {link['a']} ↔ {link['b']}")
        elif not alt:
            add("ALT_BLOCKED", f"Pas de seconde voie sans {link['a']} ↔ {link['b']}")
    danger = {tuple(c) for e in enemies for c in [*e["visible"], e["at"]]}
    stealth, proven = concealed(plan,danger) if danger else (result["compliant"], result["complete"])
    if not proven:
        add("STEALTH_LIMIT", "Recherche incomplète sur le trajet à couvert")
    elif t.get("stealth") and not stealth:
        add("NO_STEALTH", "Aucun passage à couvert avec tous les objectifs")
    for route in (fastest, rush, result["compliant"], stealth, *(a["route"] for a in alternatives)):
        if route:
            route["exposed_steps"] = sum(tuple(c) in danger for c in route["path"][1:])
    return finish(spec["name"], issues, grid=board, size=[w,h], start=plan["start"], exit=plan["exit"],
                  keys=keys, required=plan["required"], locks=locks, sections=sections, links=links, targets=t,
                  props=props, enemies=enemies, groups=groups, cell_m=spec["cell_m"], fastest=fastest,
                  compliant=result["compliant"], bypass=result["bypass"], rush=rush, repeat_pct=repeat,
                  missing_steps=missing, alternatives=alternatives, stealth=stealth,
                  complete=result["complete"] and quick["complete"] and proven and
                  all(a["complete"] for a in alternatives) and
                  not any(i["code"] in ("SEARCH_LIMIT","DEFENDER_LIMIT") for i in issues))


def render(r):
    lines = [f"{len(r['sections'])} salles • {len(r['props'])} objets • {len(r['enemies'])} adversaires"]
    if r["fastest"] and r["rush"]:
        route = r["fastest"]
        lines.append(f"Trajet minimal • {route['steps']} pas • {route['steps']*r['cell_m']:g} m "
                     f"• {route['time_ms']/1000:g} s • rapide {r['rush']['time_ms']/1000:g} s")
        if r["missing_steps"]:
            lines.append(f"Équivalent de {r['missing_steps']} pas supplémentaires à contenu inchangé")
    if r["stealth"] and r["enemies"]:
        lines.append(f"À couvert • {r['stealth']['steps']} pas")
    for a in r["alternatives"]:
        if a["route"]:
            lines.append(f"Sans {' ↔ '.join(a['link'])} • {a['route']['steps']} pas")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
