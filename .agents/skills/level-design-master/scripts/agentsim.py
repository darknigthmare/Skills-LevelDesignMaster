"""Faire jouer une maquette à plusieurs profils et conserver les actions et les déplacements."""

from collections import deque
from random import Random
from statistics import median

import blockout
import lockroute
import sessions
from audit import check, fields, named, number
from design_cli import finish, integer, run


def validate(config):
    fields(config, "seeds radius max_steps min_finish_pct max_repeat_pct", "min_speedrun_ms max_discovery_steps", "Robots")
    integer(config.get("max_discovery_steps",10000),"max_discovery_steps",1,10000)
    seeds = config["seeds"]
    check(isinstance(seeds,list) and 1 <= len(seeds) <= 24 and all(type(i) is int for i in seeds)
          and len(set(seeds)) == len(seeds), "Graines entières distinctes requises")
    integer(config["radius"],"radius",1,16)
    integer(config["max_steps"],"max_steps",1,10000)
    integer(config.get("min_speedrun_ms",0),"min_speedrun_ms")
    for item in ("min_finish_pct","max_repeat_pct"):
        check(number(config[item],item)<=100,"Pourcentage invalide")


def discover(r, seed, radius, limit):
    """Le débutant mémorise uniquement le sol et les objets atteints par son observation locale."""
    grid, start, end = r["grid"], tuple(r["start"]), tuple(r["exit"])
    keys = {tuple(v["at"]):k for k,v in r["keys"].items()}
    locks = {tuple(l["at"]):set(l["needs"]) for l in r["locks"]}
    rng = Random(seed)
    directions = [(0,1),(1,0),(0,-1),(-1,0)]
    known, visited, held, doors = set(),set(),set(),set()
    path, actions, work = [list(start)],[],0
    rw,rh = r["size"]
    maps = {tuple(v["pos"]) for v in r["sections"].values() if v["map_board"]}
    read = set()

    def near(p):
        for dx,dy in directions:
            q = x,y = p[0]+dx,p[1]+dy
            if q in locks and locks[q] - held:
                doors.add(q)
                continue
            if 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] not in "#F":
                yield q

    for step in range(limit+1):
        p = tuple(path[-1])
        visited.add(p)
        if p in keys and keys[p] not in held:
            held.add(keys[p])
            actions.append(dict(id=keys[p],step=step))
        if p == end or step == limit:
            break
        rng.shuffle(directions)
        found, queue = {p}, deque([(p,0)])
        while queue:
            u,d = queue.popleft()
            if d < radius and u != end:
                for q in near(u):
                    if q not in found:
                        found.add(q)
                        queue.append((q,d+1))
        known.update(found)
        sector = p[0]//rw,p[1]//rh
        if sector in maps and sector not in read:
            read.add(sector)
            for y in range(sector[1]*rh,(sector[1]+1)*rh):
                for x in range(sector[0]*rw,(sector[0]+1)*rw):
                    if (x,y) in locks:
                        doors.add((x,y))
                    if grid[y][x] not in "#F":
                        known.add((x,y))
        # Une commande peut rouvrir une porte déjà repérée, loin de la position actuelle.
        known.update(q for q in doors if locks[q] <= held)
        # Replanifier en restant sur les cases observées. Interdire les demi-tours sans gain.
        possible = {q for q,k in keys.items() if q in known and k not in held}
        if end in known and held.issuperset(r["required"]):
            possible = {end}
        if not possible:
            possible = {q for q in known-visited if grid[q[1]][q[0]] == "D" and locks.get(q,set()) <= held}
        first, queue, chosen, fallback = {p:None}, deque([p]),None,None
        while queue:
            u = queue.popleft()
            work += 1
            if work > 1_000_000:
                return dict(path=path,actions=actions,limit=True)
            if u not in visited and fallback is None:
                fallback = first[u]
            if u in possible or (not possible and u not in visited):
                chosen = first[u]
                break
            if u != end:
                for q in near(u):
                    if q in known and q not in first:
                        first[q] = first[u] or q
                        queue.append(q)
        # Un plan peut mentionner un objectif derrière un verrou encore fermé.
        chosen = chosen or fallback
        if chosen is None:
            break
        path.append(list(chosen))
    return dict(path=path,actions=actions)


def replay(r, name, profile, route, danger, max_steps):
    speedrun = profile == "direct" and name == "Expert"
    step_time = r["targets"]["rush_step_ms" if speedrun else "step_ms"]
    locations = {tuple(l["at"]):l["needs"] for l in r["locks"]}
    keys, owned, elapsed, seen = r["keys"],set(),0,0
    check(route["path"] and route["path"][0] == r["start"], "Origine incohérente")
    actions = {}
    for item in route["actions"]:
        check(isinstance(item,dict) and named(item.get("id")) and "step" in item, "Commande invalide")
        integer(item["step"],"step",0,len(route["path"])-1)
        check("at" not in item or item["at"]==route["path"][item["step"]],"Position de commande incohérente")
        actions.setdefault(item["step"],[]).append(item["id"])
    path = route["path"][:max_steps+1]
    spans = []
    for i,cell in enumerate(path):
        check(isinstance(cell,(list,tuple)) and len(cell)==2 and all(type(n) is int for n in cell),
              "Coordonnées entières requises")
        x,y = cell
        check(0<=y<len(r["grid"]) and 0<=x<len(r["grid"][y]) and r["grid"][y][x] not in "#F",
              "Case inaccessible au rejeu")
        if i:
            a,b = path[i-1]
            check(path[i-1] != r["exit"] and abs(x-a)+abs(y-b)==1, "Transition impossible")
            elapsed += step_time
            seen += tuple(cell) in danger
        check(owned.issuperset(locations.get(tuple(cell),[])), "Porte franchie sans objectif")
        for key in actions.get(i,[]):
            check(key not in owned and key in keys and keys[key]["at"]==cell, "Commande impossible")
            elapsed += keys[key]["use_ms"]//(2 if speedrun else 1)
            owned.add(key)
            spans.append(dict(mode="main",zone=r["name"],until_ms=elapsed,
                              action=dict(verb="activer",target=key,effect="acquis")))
    arrived = path[-1]==r["exit"]
    if elapsed and (not spans or elapsed>spans[-1]["until_ms"]):
        spans.append(dict(mode="main",zone=r["name"],until_ms=elapsed))
    log = None
    if elapsed:
        log = dict(id=name,profile=profile,source="bot",outcome="completed" if arrived else "abandoned",spans=spans)
        sessions.summarize(log,dict(min_main_ms=0,min_targets=0,max_same=100,max_gap_ms=10**9))
    return dict(id=name,path=path,steps=len(path)-1,arrived=arrived,missing=sorted(set(r["required"])-owned),
                exposed_steps=seen,time_ms=elapsed,repeat_pct=100*(len(path)-len(set(map(tuple,path))))/max(1,len(path)-1),
                session=log,limit=route.get("limit",False))


def simulate(r, config):
    validate(config)
    cap = config["max_steps"]
    danger = {tuple(p) for e in r["enemies"] for p in [e["at"],*e["visible"]]}
    issues, rows = [],[]
    def report(code, detail):
        issues.append(dict(code=code,detail=detail))

    plan = {k:r[k] for k in ("name","start","grid","exit","keys","locks")}
    all_keys = lockroute.audit(dict(plan,required=list(r["keys"]),min_ms=0,step_ms=r["targets"]["step_ms"]))
    if not all_keys["complete"] or not r["complete"]:
        report("BOT_LIMIT","Calcul de chemin incomplet")
    for title, profile, route in (("Expert","direct",r["rush"]), ("Discret","direct",r["stealth"]),
                                  ("Collection","exploration",all_keys["compliant"])):
        if route:
            row = replay(r,title,profile,route,danger,cap)
            rows.append(row)
            if not row["arrived"]:
                report("BOT_STEPS",title+" • nombre maximal de pas atteint")
            if title=="Expert" and row["arrived"] and row["time_ms"]<config.get("min_speedrun_ms",0):
                report("BOT_SHORT",f"Sortie en {row['time_ms']} ms")
            if title=="Discret" and row["exposed_steps"]:
                report("BOT_EXPOSED","Le trajet à couvert traverse une case surveillée")
        elif title!="Discret" or r["targets"].get("stealth"):
            report("BOT_NO_PATH",title+" • aucune solution utilisable")
    new = []
    for seed in config["seeds"]:
        route = discover(r,seed,config["radius"],cap)
        row = replay(r,"Découverte "+str(seed),"discovery",route,danger,cap)
        if row["limit"]:
            report("BOT_LIMIT",row["id"]+" • budget de recherche épuisé")
        new.append(row)
    rows.extend(new)
    for row in rows:
        if row["arrived"] and row["missing"]:
            report("BOT_BYPASS",row["id"]+" • sortie sans "+", ".join(row["missing"]))
    wins = [row for row in new if row["arrived"] and not row["missing"]]
    rate = 100*len(wins)/len(new)
    if rate < config["min_finish_pct"]:
        report("BOT_LOST",f"{len(wins)}/{len(new)} découvertes terminées avec les objectifs")
    worst = max(new,key=lambda a:a["repeat_pct"])
    longest = max(new,key=lambda a:a["steps"])
    if longest["steps"]>config.get("max_discovery_steps",10000):
        report("BOT_WANDER",f"{longest['id']} • {longest['steps']} pas, vérifier la signalétique")
    if worst["repeat_pct"]>config["max_repeat_pct"]:
        report("BOT_REPEAT",f"{worst['id']} • {worst['repeat_pct']:.1f} % des pas répétés")
    return finish(r["name"],issues,source="synthetic",runs=rows,success_pct=rate,
                  median_ms=median([a["time_ms"] for a in wins]) if wins else None,
                  max_repeat_pct=worst["repeat_pct"])


def audit(spec):
    fields(spec,"layout config","","Joueurs simulés")
    r = blockout.audit(spec["layout"])
    result = simulate(r,spec["config"])
    result["issues"] = r["issues"]+result["issues"]
    if result["issues"]:
        result["status"] = "review"
    return result


def render(r):
    return "\n".join(f"{a['id']} • {a['steps']} pas, {a['time_ms']/1000:g} s • "
                     + ("arrivée" if a["arrived"] else "interrompu") for a in r["runs"])


if __name__ == "__main__":
    raise SystemExit(run(audit,render,__doc__))
