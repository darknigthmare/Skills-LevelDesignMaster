"""Construire un complexe à étages en mètres et comparer ses itinéraires sous panne."""

from heapq import heappop, heappush
from math import ceil, hypot

from audit import check, fields, named
from design_cli import finish, integer, run
import geometry

EPS = 1e-8
WALL = .08
SLAB = .15


def metric(x, label, low=.001, high=10000):
    check(type(x) in (float, int) and low <= x <= high, "Mesure hors limites • "+label)
    return x


def vector(values, size, label, low=-10000):
    check(isinstance(values, list) and len(values) == size, "Coordonnées incomplètes • "+label)
    return tuple(metric(x, label, low) for x in values)


def member(name, group):
    check(named(name) and name in group, f"Référence inconnue • {name}")
    return group[name]


def overlap(a, b):
    return all(min(y,v) > max(x,u)+EPS for (x,y),(u,v) in zip(a,b))


def within(pt, rect):
    return all(lo-EPS <= val <= hi+EPS for (lo,hi), val in zip(rect,pt))


def grow(rect, by):
    return [(lo-by, hi+by) for lo,hi in rect]


def cut(a, b, obstacles):
    """Intersection intérieure d’un segment axial et d’un obstacle déjà dilaté."""
    return any(all(min(u,v) < hi-EPS and max(u,v) > lo+EPS
                   for u,v,(lo,hi) in zip(a,b,rect)) for rect in obstacles)


def shortest(graph, origin):
    best, prev = {origin: 0.}, {}
    queue = [(0.,origin)]
    while queue:
        cost, here = heappop(queue)
        if cost > best[here]:
            continue
        for there, t in graph[here].items():
            total = cost+t
            if total < best.get(there, float("inf"))-EPS:
                best[there] = total
                prev[there] = here
                heappush(queue, (total,there))
    return best, prev


def trace(prev, origin, target):
    pts = [target]
    while pts[-1] != origin:
        pts.append(prev[pts[-1]])
    return pts[::-1]


def indoors(limits, obstacles, targets):
    """Graphe orthogonal sur les côtés des obstacles dilatés et sur les accès."""
    axes = []
    for axis in (0,1):
        lo,hi = limits[axis]
        points = {p[axis] for p in targets}
        points.update(x for rect in obstacles for x in rect[axis] if lo <= x <= hi)
        axes.append(sorted(points))
    graph, above = {}, {}
    for y in axes[1]:
        left = None
        for x in axes[0]:
            p = (x,y)
            if cut(p,p,obstacles):
                continue
            graph[p] = {}
            for q in (left,above.get(x)):
                if q is not None and not cut(p,q,obstacles):
                    graph[p][q] = graph[q][p] = hypot(x-q[0],y-q[1])
            above[x] = left = p
    return graph


def stairs_line(first, last, axis, steps):
    """Trajectoire des appuis, du palier bas au palier haut."""
    point = list(first)
    path = [point.copy()]
    for i in range(1,steps+1):
        point[1] = first[1]+(last[1]-first[1])*i/steps
        path.append(point.copy())
        point[axis] = first[axis]+(last[axis]-first[axis])*i/steps
        path.append(point.copy())
    return path


def audit(spec):
    fields(spec, "name levels rooms links profiles", "props tolerance_pct", "Étages")
    check(named(spec["name"]), "Nom requis")
    for group, lo, hi in (("levels",1,16), ("rooms",2,64), ("links",1,128),
                          ("profiles",1,12), ("props",0,200)):
        table = spec.get(group,{})
        check(isinstance(table,dict) and lo <= len(table) <= hi and all(map(named,table)),
              "Effectif ou identifiant invalide • "+group)
    tolerance = metric(spec.get("tolerance_pct",2), "tolerance_pct", 0, 100)
    issues, volumes, scales, occupied, unverified = [], [], [], [], []

    def flag(code, detail):
        issues.append(dict(code=code, detail=detail))

    def box(kind, owner, rect, low, high):
        (x0,x1),(z0,z1) = rect
        if min(x1-x0,z1-z0,high-low) > EPS:
            volumes.append(dict(id=f"{kind}_{len(volumes):05d}", kind=kind, owner=owner,
                                center=[(x0+x1)/2,(low+high)/2,(z0+z1)/2],
                                size=[x1-x0, high-low, z1-z0]))

    def reserve(key, rect, low, high):
        prism = list(rect)+[(low,high)]
        for old, other in occupied:
            if overlap(prism,other):
                flag("VOLUME_OVERLAP", f"Chevauchement • {old} / {key}")
        occupied.append((key,prism))

    def dimensions(kind, key, item):
        size = vector(item["size_m"], 3, key, .001)
        if "reference_m" in item:
            nominal = vector(item["reference_m"],3,key,.001)
            errors = [(val-ref)*100/ref for val,ref in zip(size,nominal)]
            scales.append(dict(kind=kind, id=key, size_m=list(size), reference_m=list(nominal), delta_pct=errors))
            for axis, delta in zip(("largeur","hauteur","profondeur"),errors):
                if abs(delta) > tolerance+EPS:
                    flag("SCALE_DRIFT", f"{key} • {axis} • écart de {delta:+.2f} %")
        else:
            unverified.append(dict(kind=kind,id=key))
        return size

    for level, val in spec["levels"].items():
        fields(val, "y clear_m", "", level)
        metric(val["y"], level, -10000)
        metric(val["clear_m"], level)
    rooms, obstacles, ports = {}, {}, {}
    for k,item in sorted(spec["rooms"].items()):
        fields(item, "level rect", "", k)
        level = member(item["level"],spec["levels"])
        x,z,a,b = vector(item["rect"],4,k)
        check(min(a-x,b-z) >= .5, "Emprise de pièce invalide • "+k)
        rect, y = [(x,a),(z,b)], level["y"]
        rooms[k] = dict(level=item["level"], rect=rect, y=y, height=level["clear_m"], center=((x+a)/2,(z+b)/2))
        ports[k], obstacles[k] = {}, []
        box("floor",k,rect,y-SLAB,y)
        reserve("salle "+k,rect,y-SLAB,y+level["clear_m"])

    for k,p in sorted(spec.get("props",{}).items()):
        fields(p, "room at size_m", "reference_m", k)
        room = member(p["room"],rooms)
        x,z = vector(p["at"],2,k)
        w,h,d = dimensions("prop",k,p)
        rect = [(x-w/2,x+w/2),(z-d/2,z+d/2)]
        if h > room["height"]+EPS or not all(within(corner,room["rect"]) for corner in zip(*rect)):
            flag("PROP_OUTSIDE", f"{k} dépasse la pièce {p['room']}")
        items = obstacles[p["room"]]
        check(len(items)<20, "Limiter le mobilier à 20 emprises par salle")
        if any(overlap(rect,old) for old in items):
            flag("PROP_OVERLAP", f"{k} • collision de mobilier dans {p['room']}")
        items.append(rect)
        box("prop",k,rect,room["y"],room["y"]+h)

    links, wallcuts = {}, {}
    for key,link in sorted(spec["links"].items()):
        fields(link, "a b kind via width_m height_m", "steps speed_mps wait_s open_s", key)
        a,b,kind = link["a"],link["b"],link["kind"]
        ra,rb = member(a,rooms),member(b,rooms)
        check(a != b and kind in ("walk","secret","stairs","lift"), "Type ou liaison invalide • "+key)
        if ra["y"] > rb["y"]:
            a,b,ra,rb = b,a,rb,ra
        y,y2 = ra["y"],rb["y"]
        rise = y2-y
        check((rise > EPS) == (kind in ("stairs","lift")), "Type incompatible avec le dénivelé • "+key)
        check(("steps" in link) == (kind == "stairs") and
              ("speed_mps" in link) == (kind == "lift") and
              ("wait_s" not in link or kind == "lift"), "Paramètres incompatibles • "+key)
        step_count = integer(link.get("steps",1),key,1,160)
        speed = metric(link.get("speed_mps",1),key)
        wait = metric(link.get("wait_s",0),key,0)+metric(link.get("open_s",0),key,0)
        width = metric(link["width_m"],key)
        height = metric(link["height_m"],key)
        via = metric(link["via"],key,-10000)
        options = [(i,side) for i in (0,1) for side in (0,1)
                   if (rb["rect"][i][1-side]-ra["rect"][i][side])*(2*side-1) >= 2*WALL]
        check(len(options) == 1, "Prévoir un raccord droit entre salles séparées • "+key)
        axis, side = options[0]
        along, cross = axis*2, 1-axis
        ends = []
        for label,room,facing in ((a,ra,side),(b,rb,1-side)):
            lo,hi = room["rect"][cross]
            check(via-width/2 >= lo-EPS and via+width/2 <= hi+EPS, "Baie hors du côté de salle • "+key)
            check(len(ports[label]) < 12, "Limiter à 12 passages par pièce")
            face = room["rect"][axis][facing]
            point = [via,via]
            point[axis] = face
            ports[label][key] = tuple(point),axis,1-2*facing
            ends.append([point[0],room["y"],point[1]])
            wallcuts.setdefault((label,axis,facing),[]).append((via-width/2,via+width/2,height))
        low,high = sorted(p[along] for p in ends)
        length = high-low
        rect = [(via-width/2, via+width/2)]*2
        rect[axis] = low,high
        housing = rect.copy()
        housing[cross] = (via-width/2-WALL,via+width/2+WALL)
        reserve("liaison "+key, housing, y-SLAB, y2+height)
        if height > min(ra["height"],rb["height"])+EPS:
            flag("APERTURE_HEIGHT", f"{key} • baie plus haute que le volume libre")
        for direction in (-1,1):
            panel = rect.copy()
            panel[axis] = low+WALL,high-WALL
            edge = via+direction*width/2
            panel[cross] = sorted((edge,edge+direction*WALL))
            box("rail",key,panel,y-SLAB,y2+height)
        cabin = None
        if kind == "stairs":
            path = stairs_line(ends[0],ends[1],along,step_count)
            for i in range(step_count):
                tread = rect.copy()
                tread[axis] = sorted((path[i*2][along],path[i*2+2][along]))
                box("step",key,tread,y-SLAB,path[i*2+2][1])
        elif kind == "lift":
            # La plateforme mobile passe entre les linteaux des deux paliers.
            platform = rect.copy()
            check(length > 2*WALL+EPS, "Cabine sans profondeur utile • "+key)
            platform[axis] = low+WALL,high-WALL
            cabin = length-2*WALL
            box("lift",key,platform,y-SLAB,y)
            for lo,hi,base in ((low,low+WALL,ends[0 if side else 1][1]),
                               (high-WALL,high,ends[1 if side else 0][1])):
                sill = rect.copy()
                sill[axis] = lo,hi
                box("sill",key,sill,base-SLAB,base)
            middle = ends[0].copy()
            middle[along] = (low+high)/2
            up = middle.copy()
            up[1] = y2
            path = [ends[0],middle,up,ends[1]]
        else:
            box("passage",key,rect,y-SLAB,y)
            path = ends
        links[key] = dict(a=a,b=b,kind=kind,width_m=width,height_m=height,run_m=length,
                          rise_m=rise,step_m=rise/step_count if kind == "stairs" else 0,
                          tread_m=length/step_count if kind == "stairs" else 0,
                          lift_s=rise/speed if kind == "lift" else 0,cabin_m=cabin,wait_s=wait,path=path)

    # Chaque baie divise le mur en jambages et linteau, y compris côté haut.
    for k,room in rooms.items():
        y = room["y"]
        top = y+room["height"]
        for axis in (0,1):
            for side in (0,1):
                wall = list(room["rect"])
                edge = wall[axis][side]
                wall[axis] = sorted((edge,edge+(2*side-1)*WALL))
                cursor,stop = wall[1-axis]
                for lo,hi,h in sorted(wallcuts.get((k,axis,side),[])):
                    if lo < cursor-EPS:
                        flag("PORT_OVERLAP", f"Baies superposées • {k}")
                    wall[1-axis] = cursor,lo
                    box("wall",k,wall,y,top)
                    wall[1-axis] = lo,hi
                    box("lintel",k,wall,y+h,top)
                    cursor = max(cursor,hi)
                wall[1-axis] = cursor,stop
                box("wall",k,wall,y,top)

    routes = {}
    for profile,p in sorted(spec["profiles"].items()):
        fields(p, "start exit size_m speed_mps margin_m max_step_m min_tread_m",
               "reference_m secret require_outage turn_m", profile)
        w,h,d = dimensions("profile",profile,p)
        margin = metric(p["margin_m"],profile,0,100)
        speed = metric(p["speed_mps"],profile)
        max_step = metric(p["max_step_m"],profile,0,10)
        min_tread = metric(p["min_tread_m"],profile,0,10)
        radius = metric(p.get("turn_m",hypot(w,d)),profile,max(w,d),20000)/2+margin
        check(all(type(p.get(k,False)) is bool for k in ("secret","require_outage")), "Option booléenne requise")
        start,end = p["start"],p["exit"]
        check(named(start) and named(end) and start in rooms and end in rooms and start != end, "Départ et sortie requis")
        routes[profile] = solve(rooms,obstacles,ports,links,p,w,h,d,margin,speed,max_step,min_tread,radius)
        if not routes[profile]["normal"]:
            flag("NO_ROUTE", f"{profile} • {start} vers {end} inaccessible")
        elif p.get("require_outage") and not routes[profile]["outage"]:
            flag("LIFT_OUTAGE", f"{profile} • aucune issue avec les ascenseurs arrêtés")
    return finish(spec["name"],issues,unit="m",levels=spec["levels"],rooms=rooms,links=links,
                  profiles=spec["profiles"],routes=routes,scales=scales,unverified=unverified,volumes=volumes)


def solve(rooms,obstacles,ports,links,p,w,h,d,margin,speed,max_step,min_tread,radius):
    start,end = (p["start"],""),(p["exit"],"")
    graph = {start:{},end:{}}
    arcs, rejected, anchors = {}, {}, {}
    inaccessible = []
    for key,j in links.items():
        reasons = []
        if w+2*margin > j["width_m"]+EPS:
            reasons.append("width")
        if h+margin > j["height_m"]+EPS:
            reasons.append("height")
        if j["kind"] == "lift" and d+2*margin > j["cabin_m"]+EPS:
            reasons.append("cabin")
        if j["kind"] == "stairs":
            # Quand le pied monte, le dos reste un instant sous le linteau bas.
            count = ceil((WALL+d/2+margin)/j["tread_m"]-EPS)
            if h+margin+min(j["rise_m"],count*j["step_m"]) > j["height_m"]+EPS:
                reasons.append("headroom")
            if j["step_m"] > max_step+EPS:
                reasons.append("step")
            if j["tread_m"]+EPS < min_tread:
                reasons.append("tread")
        if j["kind"] == "secret" and not p.get("secret"):
            reasons.append("secret")
        if reasons:
            rejected[key] = reasons

    def edge(a,b,pts,dist,t,link=None):
        for u,v,poly in ((a,b,pts),(b,a,pts[::-1])):
            graph.setdefault(u,{})[v] = t
            arcs[u,v] = dict(link=link, path=poly, distance_m=dist)

    for label,room in rooms.items():
        limits = grow(room["rect"],-radius)
        solids = [grow(o,radius) for o in obstacles[label]]
        low = room["height"]+EPS < h+margin
        targets = {}
        for key,(door,axis,sign) in ports[label].items():
            target = list(door)
            target[axis] += radius*sign
            if low or not within(target,limits) or cut(door,target,solids):
                rejected.setdefault(key,[]).append("approach/"+label)
            elif key not in rejected:
                targets[key] = tuple(target)
        center = room["center"]
        if label in (p["start"],p["exit"]):
            if low or not within(center,limits) or cut(center,center,solids):
                inaccessible.append(label)
            else:
                targets[""] = center
        y = room["y"]
        for key,(x,z) in targets.items():
            anchors[label,key] = [x,y,z]
        if len(targets)<2:
            continue
        local = indoors(limits,solids,targets.values())
        ids = sorted(targets)
        for i,key in enumerate(ids[:-1]):
            u = targets[key]
            best, prev = shortest(local,u)
            for other in ids[i+1:]:
                v = targets[other]
                if v not in best:
                    if label not in inaccessible:
                        inaccessible.append(label)
                    continue
                points = [[x,y,z] for x,z in trace(prev,u,v)]
                edge((label,key),(label,other),points,best[v],best[v]/speed)

    for key,j in links.items():
        if key in rejected:
            continue
        a,b = (j["a"],key),(j["b"],key)
        distance = 2*radius+j["run_m"]+j["rise_m"]
        t = ((distance-j["rise_m"])/speed+j["lift_s"] if j["kind"]=="lift" else distance/speed)
        edge(a,b,[anchors[a]]+j["path"]+[anchors[b]],distance,t+j["wait_s"],key)

    def travel(outage):
        network = graph
        if outage:
            network = {u:{v:t for v,t in row.items()
                          if links.get(arcs[u,v]["link"],{}).get("kind") != "lift"}
                       for u,row in graph.items()}
        best,prev = shortest(network,start)
        if end not in best:
            return None
        nodes = trace(prev,start,end)
        path,used,sequence = [],[],[p["start"]]
        dist,wait = 0.,0.
        for a,b in zip(nodes,nodes[1:]):
            arc = arcs[a,b]
            for pt in arc["path"]:
                if not path or pt != path[-1]:
                    path.append(pt)
            dist += arc["distance_m"]
            if arc["link"] is not None:
                key = arc["link"]
                used.append(key)
                wait += links[key]["wait_s"]
                sequence.append(b[0])
        return dict(time_s=best[end],move_s=best[end]-wait,wait_s=wait,distance_m=dist,
                    rooms=sequence,links=used,path=path)

    return dict(normal=travel(False),outage=travel(True),rejected=rejected,blocked_rooms=inaccessible,
                clearance_m=radius)


def obj(result):
    return geometry.obj(result)


def render(result):
    lines = [f"{len(result['levels'])} niveaux • {len(result['rooms'])} pièces • {len(result['volumes'])} volumes"]
    lines.append(f"{len(result['scales'])} gabarits comparés • {len(result['unverified'])} sans référence")
    for key,r in result["routes"].items():
        for label,mode in (("normal","normal"),("panne","outage")):
            trip = r[mode]
            text = (f"{trip['distance_m']:.2f} m en {trip['time_s']:.2f} s • "+" → ".join(trip["rooms"])
                    if trip else "trajet impossible")
            lines.append(f"{key} • {label} • {text}")
        for link,reasons in r["rejected"].items():
            lines.append(f"  {link} • "+", ".join(reasons))
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit,render,__doc__))
