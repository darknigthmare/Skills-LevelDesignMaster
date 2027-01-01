"""Mesurer ce qu’un joueur voit et ce qui le menace sur un trajet horodaté. Voir references/pression.md."""

from math import atan2, degrees, dist
from audit import check, fields, named, number
from design_cli import finish, integer, run
from population import box, vector
from sightlines import entry, probe, validate_view

EPS = 1e-9


def validate(spec):
    fields(spec, "name unit dimensions camera samples props enemies blocks targets", "up_axis covers", "Trajet")
    dim = integer(spec["dimensions"], "dimensions", 2, 3)
    check(named(spec["name"]) and named(spec["unit"]), "Nom et unité requis")
    if dim == 3:
        integer(spec.get("up_axis"), "up_axis", 0, 2)
    else:
        check("up_axis" not in spec, "Axe vertical réservé à la 3D")

    def point(p, k):
        check(isinstance(p,list) and len(p)==dim and
              all(type(x) in (float,int) and abs(x)<=10**8 for x in p), "Point hors limites • "+k)
        return vector(p,dim,k)

    t = spec["targets"]
    fields(t, "notice_ms max_interval_ms max_step opening_ms opening_distance corridor "
           "max_open_props max_open_enemies max_visible_props max_groups max_pressure "
           "min_rest_ms max_hot_ms flank_gap_deg cover_range", "max_quiet_ms max_quiet_distance", "Cibles")
    for k in ("notice_ms","max_interval_ms","opening_ms","max_open_props","max_open_enemies",
              "max_visible_props","max_groups","max_pressure","min_rest_ms","max_hot_ms","max_quiet_ms"):
        if k in t:
            integer(t[k], k, int(k in ("notice_ms","max_interval_ms")))
    for k in ("opening_distance","corridor","cover_range","max_step","max_quiet_distance"):
        if k in t:
            number(t[k],k,k=="max_step")
    check(number(t["flank_gap_deg"],"flank_gap_deg",True) <= 180, "Angle libre de 0° exclu à 180° inclus")
    for k,limit in (("props",2000),("enemies",512),("blocks",512),("covers",128)):
        table = spec.get(k,{})
        check(isinstance(table,dict) and len(table)<=limit and all(map(named,table)), "Table invalide • "+k)
    props, enemies = spec["props"], spec["enemies"]
    check(not props.keys() & enemies.keys(), "Identifiant commun à un objet et un ennemi")
    samples, camera = spec["samples"],spec["camera"]
    fields(camera, "range fov_deg", "", "Caméra")
    number(camera["range"],"range",True)
    check(number(camera["fov_deg"],"fov_deg",True)<=360, "Ouverture de caméra invalide")
    check(isinstance(samples,list) and 2 <= len(samples) <= 20000, "De 2 à 20 000 relevés requis")
    n, m, c = len(samples),len(props)+2*len(enemies),len(spec.get("covers",{}))
    work = (n*(m+c+1)+c*len(enemies))*(1+len(spec["blocks"]))
    check(work <= 3000000, "Découper le parcours ou retirer les obstacles lointains")
    last = -1
    for s in samples:
        fields(s, "at_ms at facing", "range fov_deg hidden protected_from", "Relevé")
        now = integer(s["at_ms"],"at_ms")
        check(now==0 if last==-1 else now>last, "Horodatage initial nul puis strictement croissant")
        last = now
        for k in ("at","facing"):
            point(s[k],k)
        validate_view(dict(camera,**s),dim,"Caméra")
        for k in ("hidden","protected_from"):
            ids = s.get(k,[])
            check(isinstance(ids,list) and all(named(v) and (v in enemies or (k=="hidden" and v in props))
                                              for v in ids) and len(ids)==len(set(ids)), "Masque invalide • "+k)
    check(t["opening_ms"] <= last, "L’ouverture dépasse la durée du trajet")
    for k,obj in {**props,**enemies}.items():
        required = "at group weight range facing fov_deg" if k in enemies else "at"
        fields(obj,required,"read_range must_notice",k)
        point(obj["at"],k)
        if "read_range" in obj:
            number(obj["read_range"],"read_range",True)
        check(type(obj.get("must_notice",False)) is bool, "must_notice booléen requis")
        if k in enemies:
            check(named(obj["group"]), "Groupe requis • "+k)
            integer(obj["weight"],"weight",1)
            point(obj["facing"],k)
            validate_view(obj,dim,k)
    for k,p in spec.get("covers",{}).items():
        point(p,k)
    for k,b in spec["blocks"].items():
        fields(b,"box","channels",k)
        for corner in box(b["box"],dim,k):
            point(corner,k)
        channels = b.get("channels",["sight","fire","move"])
        check(isinstance(channels,list) and channels and all(v in ("sight","fire","move") for v in channels)
              and len(channels)==len(set(channels)), "Canaux d’obstacle invalides • "+k)


def closest(p,segments):
    """Abscisse du pied de la projection, puis écart latéral. Premier passage en cas d’égalité."""
    best = None
    for a,b,start,length in segments:
        unit = [(y-x)/length for x,y in zip(a,b)] if length else [0]*len(p)
        along = min(length,max(0,sum((y-x)*d for x,y,d in zip(a,p,unit))))
        offset = dist(p,[x+along*d for x,d in zip(a,unit)])
        if best is None or offset < best[0]-EPS:
            best = (offset,start+along)
    return dict(offset=best[0],station=best[1],first_seen_ms=None,noticed_ms=None,
                visible_ms=0,longest_ms=0,first_attack_ms=None)


def clear_arc(at,attackers,enemies,axes):
    """Plus grand secteur horizontal entre deux directions de danger."""
    i,j = axes
    angles = []
    for key in attackers:
        p = enemies[key]["at"]
        x,y = p[i]-at[i],p[j]-at[j]
        if x or y:
            angles.append(degrees(atan2(y,x)))
    if len(angles)<2:
        return 360
    angles.sort()
    return max(b-a for a,b in zip(angles,angles[1:]+[angles[0]+360]))


def audit(spec):
    validate(spec)
    t, samples, blocks = spec["targets"],spec["samples"],spec["blocks"]
    props, enemies = spec["props"],spec["enemies"]
    axes = [i for i in range(spec["dimensions"]) if i!=spec.get("up_axis")]
    records, segments, frames, spans, issues = {},[],[],[],[]
    unit = spec["unit"]

    def flag(code,detail):
        issues.append(dict(code=code,detail=detail))

    def obstruction(a,b):
        return next((k for k,v in blocks.items() if "move" in v.get("channels",["move"])
                     and entry(a,b,v["box"]) is not None), None)

    def reaches(e,p):
        return probe(blocks,"fire",e["at"],p,e["range"],e)["result"]=="clear"

    safe = {k:p for k,p in spec.get("covers",{}).items() if not any(reaches(e,p) for e in enemies.values())}
    total = 0
    for s,nxt in zip(samples,samples[1:]):
        a,b = s["at"],nxt["at"]
        length = dist(a,b)
        segments.append((a,b,total,length))
        total += length
    items = {**props,**enemies}
    for k,obj in items.items():
        records[k] = closest(obj["at"],segments)
    streak = dict.fromkeys(items,0)
    coarse = blocked = None
    for s,nxt,(at,end,station,length) in zip(samples,samples[1:],segments):
        now,until = s["at_ms"],nxt["at_ms"]
        dt = until-now
        if not coarse and (dt>t["max_interval_ms"] or length>t["max_step"]+EPS):
            coarse = f"À {now} ms • intervalle de {dt} ms et {length:g} {unit}, rapprocher les relevés"
        if not blocked:
            obstacle = obstruction(at,end)
            if obstacle:
                blocked = f"À {now} ms • traversée de {obstacle}, vérifier le trajet exporté"
        view = dict(spec["camera"],**s)
        hidden, protected = set(s.get("hidden",[])),set(s.get("protected_from",[]))
        visible, read_props, read_enemies, incoming, groups = [],[],[],[],{}
        props_at = now
        for k,obj in items.items():
            r = records[k]
            limit = min(view["range"],obj.get("read_range",view["range"]))
            if k not in hidden and probe(blocks,"sight",at,obj["at"],limit,view)["result"]=="clear":
                visible.append(k)
                if r["first_seen_ms"] is None:
                    r["first_seen_ms"] = now
                streak[k] += dt
                r["visible_ms"] += dt
                r["longest_ms"] = max(r["longest_ms"],streak[k])
                if streak[k] >= t["notice_ms"]:
                    ready = until-streak[k]+t["notice_ms"]
                    if r["noticed_ms"] is None:
                        r["noticed_ms"] = ready
                    if k in enemies:
                        read_enemies.append(k)
                        group = obj["group"]
                        groups[group] = min(ready,groups.get(group,ready))
                    else:
                        read_props.append(k)
                        props_at = max(props_at,ready)
            else:
                streak[k] = 0
            if k in enemies and k not in protected and reaches(obj,at):
                incoming.append(k)
                if r["first_attack_ms"] is None:
                    r["first_attack_ms"] = now
        pressure = sum(enemies[k]["weight"] for k in incoming)
        gap = clear_arc(at,incoming,enemies,axes)
        nearby = [k for k,p in safe.items() if dist(at,p)<=t["cover_range"]+EPS and not obstruction(at,p)]
        trapped = gap<=t["flank_gap_deg"]+EPS and not nearby
        frames.append(dict(at_ms=now,end_ms=until,at=at,station=station,visible=visible,
                           props=read_props,enemies=read_enemies,groups=sorted(groups),incoming=incoming,
                           props_at_ms=props_at,groups_at_ms=max([now,*groups.values()]),
                           pressure=pressure,clear_arc_deg=gap,covers=nearby,trapped=trapped))
        if not spans or spans[-1]["hot"] != bool(incoming):
            spans.append(dict(hot=bool(incoming),begin_ms=now,station=station))
        span = spans[-1]
        span.update(end_ms=until,duration_ms=until-span["begin_ms"],distance=station+length-span["station"])

    if coarse:
        flag("SAMPLING",coarse)
    if blocked:
        flag("ROUTE_BLOCKED",blocked)
    for k,obj in items.items():
        r = records[k]
        if obj.get("must_notice") and r["noticed_ms"] is None:
            flag("MISSED_ITEM",f"{k} • {r['longest_ms']} ms visibles sans interruption sur {t['notice_ms']} requises")

    opening, peak = {},{}
    for kind,table,code in (("props",props,"OPEN_PROPS"),("enemies",enemies,"OPEN_ENEMIES")):
        near,early = [],[]
        for k in table:
            r = records[k]
            if r["station"]<=t["opening_distance"]+EPS and r["offset"]<=t["corridor"]+EPS:
                near.append(k)
            if any(ms is not None and ms<=t["opening_ms"] for ms in (r["noticed_ms"],r["first_attack_ms"])):
                early.append(k)
        both = sorted(set(near+early))
        opening[kind] = dict(near=near,early=early,items=both)
        limit = t["max_open_"+kind]
        if len(both)>limit:
            flag(code,f"Départ • {len(both)} sur {limit} autorisés • "+", ".join(both))
    for k,target,code,label in (("props","max_visible_props","PROP_VIEW","objets"),
                                ("groups","max_groups","GROUP_VIEW","groupes"),
                                ("pressure","max_pressure","PRESSURE_PEAK","pression")):
        def score(frame):
            return frame[k] if k=="pressure" else len(frame[k])
        worst = max(frames,key=score)
        value = score(worst)
        names = worst["incoming" if k=="pressure" else k]
        when = worst.get(k+"_at_ms",worst["at_ms"])
        peak[k] = dict(value=value,at_ms=when,items=names)
        if value>t[target]:
            flag(code,f"À {when} ms • {label} {value}/{t[target]} • "+", ".join(names))
    crowded = [f for f in frames if f["trapped"]]
    if crowded:
        worst = min(crowded,key=lambda f:f["clear_arc_deg"])
        flag("CROSSFIRE",f"À {worst['at_ms']} ms • secteur libre de {worst['clear_arc_deg']:.1f}° "
             f"sans abri direct à {t['cover_range']:g} {unit} • "+", ".join(worst["incoming"]))
    for i,span in enumerate(spans):
        dt = span["duration_ms"]
        length = span["distance"]
        label = f"De {span['begin_ms']} à {span['end_ms']} ms • {dt} ms sur {length:g} {unit}"
        if span["hot"]:
            if dt>t["max_hot_ms"]:
                flag("LONG_EXPOSURE",label+" sous menace continue")
        else:
            if dt>t.get("max_quiet_ms",dt) or length>t.get("max_quiet_distance",length)+EPS:
                flag("LONG_QUIET",label+" sans menace")
            if 0<i<len(spans)-1 and dt<t["min_rest_ms"]:
                flag("SHORT_REST",label+" de répit entre deux expositions")
    return finish(spec["name"],issues,unit=unit,duration_ms=samples[-1]["at_ms"],distance=total,
                  props={k:records[k] for k in props},enemies={k:records[k] for k in enemies},
                  opening=opening,peak=peak,frames=frames,spans=spans)


def render(r):
    opening,peak = r["opening"],r["peak"]
    hot = sum(s["duration_ms"] for s in r["spans"] if s["hot"])
    return "\n".join([
        f"{r['distance']:g} {r['unit']} en {r['duration_ms']/1000:g} s • {hot/1000:g} s sous menace",
        f"Départ • {len(opening['props']['items'])}/{len(r['props'])} objets • "
        f"{len(opening['enemies']['items'])}/{len(r['enemies'])} ennemis",
        f"Pics observés • objets {peak['props']['value']} • groupes dans la même vue "
        f"{peak['groups']['value']} • pression {peak['pressure']['value']}"])


if __name__ == "__main__":
    raise SystemExit(run(audit,render,__doc__))
