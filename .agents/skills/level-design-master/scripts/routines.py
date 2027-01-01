"""Simuler des horaires, patrouilles et rencontres sur une grille meublée, puis rejouer un incident."""

from collections import defaultdict, deque

from audit import check, fields, named
from design_cli import finish, integer, run


def bind(spec, decor):
    """Recopier les vrais accès du décor. Revalider ensuite les départs et chemins."""
    check(isinstance(decor,dict) and decor.get("feasible") is True and decor.get("complete")
          and "grid" in decor and "posts" in decor, "Décor non résolu")
    return dict(spec, grid=decor["grid"], posts=decor["posts"])


def validate(spec):
    fields(spec, "name grid posts waypoints actors tick_ms ticks",
           "incident max_states max_conflict_ticks", "Horaires")
    grid = spec["grid"]
    check(named(spec["name"]) and isinstance(grid,list) and 1 <= len(grid) <= 64 and
          all(isinstance(row,str) and 1 <= len(row) == len(grid[0]) <= 64
              and set(row) <= set("#F.=D") for row in grid), "Nom et grille rectangulaire requis")
    floor = {(x,y) for y,row in enumerate(grid) for x,c in enumerate(row) if c not in "#F"}

    def point(p):
        check(isinstance(p,list) and len(p)==2 and all(type(n) is int for n in p)
              and tuple(p) in floor, f"Case libre requise • {p}")
        return tuple(p)

    integer(spec["tick_ms"],"tick_ms",1,60000)
    ticks = integer(spec["ticks"],"ticks",1,3600)
    integer(spec.get("max_states",250000),"max_states",1,2000000)
    integer(spec.get("max_conflict_ticks",ticks),"max_conflict_ticks",0,ticks)
    incident = spec.get("incident")
    if "incident" in spec:
        fields(incident, "at name closed deadline", "", "Incident")
        at = integer(incident["at"],"at",0,ticks-1)
        integer(incident["deadline"],"deadline",at+1,ticks)
        blocked = incident["closed"]
        check(named(incident["name"]) and isinstance(blocked,list) and len(blocked)<=512
              and len({point(c) for c in blocked})==len(blocked), "Cases fermées distinctes requises")
    posts, occupied = {}, set()
    for category in ("posts","waypoints"):
        places = spec[category]
        check(isinstance(places,dict) and len(places)<=128 and all(map(named,places)),
              "Dictionnaire de postes invalide")
        for key, positions in places.items():
            check(key not in posts and isinstance(positions,list) and 1 <= len(positions) <= 64,
                  "Poste répété ou capacité invalide • "+key)
            sites = set(map(point,positions))
            check(len(sites)==len(positions) and sites.isdisjoint(occupied), "Postes superposés • "+key)
            occupied.update(sites)
            posts[key] = sites
    actors, initial, meetings = spec["actors"], {}, defaultdict(list)
    check(isinstance(actors,dict) and 1 <= len(actors) <= 16 and all(map(named,actors))
          and ticks*len(actors) <= 12000, "De 1 à 16 acteurs et 12 000 états temporels maximum")
    for actor, data in actors.items():
        fields(data,"role start agenda","loop response",actor)
        check(named(data["role"]) and type(data.get("loop",False)) is bool, "Rôle ou boucle invalide")
        start = point(data["start"])
        check(start not in initial.values(), "Départs superposés")
        initial[actor] = start
        check(("response" in data)==bool(incident), "Une réaction par acteur en cas d’incident")
        if incident:
            fields(data["response"], "delay agenda", "", "Réaction")
            integer(data["response"]["delay"], "delay", 0, ticks)
        for phase in (("normal","alarm") if incident else ("normal",)):
            tasks = data["agenda"] if phase=="normal" else data["response"]["agenda"]
            check(isinstance(tasks,list) and 1 <= len(tasks) <= 64, "Programme de 1 à 64 tâches attendu")
            for task in tasks:
                fields(task,"post action ticks","after meet",actor)
                check(named(task["action"]) and named(task["post"]) and task["post"] in posts,
                      "Action ou destination invalide • "+actor)
                integer(task["ticks"],"ticks",1,3600)
                integer(task.get("after",0),"after",0,3600)
                if "meet" in task:
                    check(named(task["meet"]) and (phase!="normal" or not data.get("loop",False)),
                          "Les rencontres sont réservées aux programmes finis")
                    meetings[task["meet"]].append((actor,phase,task["post"],task["ticks"]))
    for label, members in meetings.items():
        check(len(members)>=2 and len({m[0] for m in members})==len(members) and
              len({m[1:] for m in members})==1, "Participants distincts, phase, poste et durée communs • "+label)
    return floor, posts, initial, {k:sorted(m[0] for m in members) for k,members in meetings.items()}


class Limit(Exception):
    pass


def gathered(places):
    """Les participants occupent un groupe d’emplacements voisins, pas deux stations éloignées."""
    cells = set(places)
    queue = [cells.pop()]
    for x,y in queue:
        for p in ((x+1,y),(x,y+1),(x-1,y),(x,y-1)):
            if p in cells:
                cells.remove(p)
                queue.append(p)
    return not cells


def audit(spec, decor=None):
    floor, posts, positions, meetings = validate(spec)
    if decor is not None:
        bound = bind(spec,decor)
        check(spec["posts"]==bound["posts"] and spec["grid"]==bound["grid"],
              "Grille ou postes différents du décor fourni")
    actors, incident = spec["actors"], spec.get("incident")
    budget, ticks = spec.get("max_states",250000), spec["ticks"]
    actors_in_order = sorted(actors)
    events, issues, states = [], [], 0
    tracks = {k:dict(index=0, work=0, wait=0, meet_wait=0, moves=0, streak=0, done_at=None,
                     cycles=0, response_at=None) for k in actors}
    frames = [dict(tick=0, positions={k:list(v) for k,v in positions.items()}, modes={}, actions={})]
    phase, offset, closed = "normal", 0, set()
    peak = dict.fromkeys(posts,0)
    passed = set()
    reported = set()

    def warn(code, who, detail):
        if (code,who) not in reported:
            issues.append(dict(code=code, detail=f"{who} • {detail}"))
            reported.add((code,who))

    def agenda(k):
        a = actors[k]
        return a["agenda"] if phase=="normal" else a["response"]["agenda"]

    def current(k):
        i = tracks[k]["index"]
        return agenda(k)[i] if i<len(agenda(k)) else None

    def step(start, goals, obstacles):
        """Un déplacement cardinal au maximum. Chaque recherche respecte le budget global."""
        nonlocal states
        if not goals-obstacles-closed:
            return None
        queue, first = deque([start]), {start:None}
        while queue:
            if states>=budget:
                raise Limit
            states += 1
            x,y = q = queue.popleft()
            if q in goals and q not in closed:
                return first[q]
            for p in ((x+1,y),(x,y+1),(x-1,y),(x,y-1)):
                if p in floor and p not in first and p not in obstacles and p not in closed:
                    first[p] = first[q] or p
                    queue.append(p)
        return None

    def snapshot(elapsed):
        taken = set(positions.values())
        for k,sites in posts.items():
            peak[k] = max(peak[k],len(taken & sites))
        if incident and elapsed==incident["deadline"]:
            for actor in actors:
                if tracks[actor]["done_at"] is None:
                    warn("RESPONSE_LATE",actor,f"réaction inachevée à la limite du pas {elapsed}")

    snapshot(0)
    complete = True
    for t in range(ticks):
        if incident and t==incident["at"]:
            phase,offset = "alarm",t
            closed = set(map(tuple,incident["closed"]))
            events.append(dict(tick=t,kind="incident",name=incident["name"]))
            for k,track in tracks.items():
                delay = actors[k]["response"]["delay"]
                track.update(index=0,work=0,streak=0,done_at=None,response_at=t+delay)
                if positions[k] in closed:
                    warn("DOOR_OCCUPIED",k,f"fermeture sur la position {list(positions[k])} au pas {t}")
        modes, actions, ready, moving = {}, {}, set(), []
        for k in actors_in_order:
            task = current(k)
            if task is None:
                modes[k] = "finished"
                continue
            actions[k] = task["action"]
            if (phase=="alarm" and t<tracks[k]["response_at"]) or t<offset+task.get("after",0):
                modes[k] = "scheduled"
            elif positions[k] in posts[task["post"]]-closed:
                ready.add(k)
            else:
                moving.append(k)
        for k in sorted(ready):
            label = current(k).get("meet")
            together = not label or (ready.issuperset(meetings[label]) and
                                     all(current(p).get("meet")==label for p in meetings[label]) and
                                     gathered(positions[p] for p in meetings[label]))
            modes[k] = "work" if together else "meet"

        # Le plus longtemps bloqué passe en premier. Les autres restent des obstacles
        # jusqu’à leur déplacement. Une case libérée peut être suivie sans échange frontal.
        occupied = set(positions.values())
        ordered = sorted(moving, key=lambda a:(-tracks[a]["streak"],(actors_in_order.index(a)-t)%len(actors)))
        updated = positions.copy()
        try:
            for k in ordered:
                start = positions[k]
                targets = posts[current(k)["post"]]
                occupied.remove(start)
                nxt = step(start,targets,occupied)
                if nxt is not None:
                    updated[k],modes[k] = nxt,"move"
                elif step(start,targets,set()) is None:
                    modes[k] = "unreachable"
                else:
                    modes[k] = "queue"
                occupied.add(updated[k])
        except Limit:
            complete = False
            warn("ROUTINE_LIMIT","Recherche",f"budget de {budget} cases atteint avant la fin du pas {t+1}")
            break

        positions = updated
        for k in actors_in_order:
            track,task,mode = tracks[k],current(k),modes[k]
            if mode=="unreachable":
                warn("ROUTINE_BLOCKED",k,f"{task['post']} inaccessible au pas {t}")
            if mode=="queue":
                track["wait"] += 1
                track["streak"] += 1
                if track["wait"] > spec.get("max_conflict_ticks",ticks):
                    warn("QUEUE_LONG",k,f"attente cumulée excessive au pas {t+1} vers {task['post']}")
            else:
                track["streak"] = 0
            if mode=="move":
                track["moves"] += 1
            if mode=="meet":
                track["meet_wait"] += 1
            if mode!="work":
                continue
            track["work"] += 1
            if track["work"]!=task["ticks"]:
                continue
            events.append(dict(tick=t+1,kind="task",actor=k,action=task["action"],post=task["post"],phase=phase))
            label = task.get("meet")
            if label and label not in passed:
                events.append(dict(tick=t+1,kind="meet",name=label,actors=meetings[label],post=task["post"]))
                passed.add(label)
            track["work"] = 0
            track["index"] += 1
            if current(k) is None:
                if phase=="normal" and actors[k].get("loop",False):
                    track["cycles"] += 1
                    track["index"] = 0
                else:
                    track["done_at"] = t+1
        snapshot(t+1)
        frames.append(dict(tick=t+1,positions={k:list(positions[k]) for k in actors_in_order},
                           modes=modes,actions=actions))
    if complete:
        for label in sorted(meetings.keys()-passed):
            warn("MEET_MISSED",label,"rencontre non achevée • vérifier les horaires et la capacité du poste")
        for k,a in sorted(actors.items()):
            if tracks[k]["done_at"] is None and not incident and not a.get("loop",False):
                warn("AGENDA_SHORT",k,f"tâche inachevée • {current(k)['action']}")
            if a.get("loop",False) and not tracks[k]["cycles"]:
                warn("PATROL_SHORT",k,"aucune ronde complète avant la fin ou l’alerte")
    stats = {k:dict(role=actors[k]["role"],moves=v["moves"],wait=v["wait"],meet_wait=v["meet_wait"],cycles=v["cycles"],
                    response_at=v["response_at"],done_at=v["done_at"]) for k,v in sorted(tracks.items())}
    return finish(spec["name"],issues,complete=complete,states=states,tick_ms=spec["tick_ms"],
                  elapsed_ticks=len(frames)-1,actors=stats,peak=peak,meetings=sorted(passed),
                  grid=list(spec["grid"]),posts=spec["posts"],waypoints=spec["waypoints"],
                  incident=incident,frames=frames,events=events)


def render(r):
    lines = [f"Simulation • {r['elapsed_ticks']*r['tick_ms']/1000:g} s • {len(r['actors'])} acteurs • "
             f"rencontres • {len(r['meetings'])}"]
    for k,actor in r["actors"].items():
        line = f"{k} • {actor['role']} • {actor['moves']} pas • attente de circulation {actor['wait']} pas"
        if actor["cycles"]:
            line += f" • rondes achevées {actor['cycles']}"
        if actor["done_at"] is not None:
            line += f" • fin à {actor['done_at']*r['tick_ms']/1000:g} s"
        lines.append(line)
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
