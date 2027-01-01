"""Construire un parcours nautique continu et éprouver ses passages à pleine vitesse."""

import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from random import Random
import sys

import expedition
import review
from audit import check, fields, named, number
from design_cli import finish, integer


def merge(intervals):
    result = []
    for a,b in sorted(intervals):
        if a > b:
            continue
        if result and result[-1][1] >= a:
            result[-1][1] = max(result[-1][1],b)
        else:
            result.append([a,b])
    return result


def witness(rows, speed, lateral, radius):
    """Propager les intervalles admissibles puis reconstruire un trajet sans choc entre les sections."""
    available = [[(0,0)]]
    for prev,row in zip(rows,rows[1:]):
        reach = (row["s"]-prev["s"])*lateral/speed
        valid = [(a+radius,b-radius) for a,b in row["passages"] if b-a>=radius*2]
        options = merge((max(lo,a-reach),min(hi,b+reach))
                        for lo,hi in valid for a,b in available[-1])
        if not options:
            return None,row["s"]
        available.append(options)
    x,path = rows[-1]["x"],[]
    for i in reversed(range(len(rows))):
        x = min((max(lo,min(hi,x)) for lo,hi in available[i]), key=lambda v:abs(v-x))
        path.append(x)
    return list(reversed(path)),None


def generate(station, option, key, speed, lateral, radius, operation=None):
    length = option["distance"]
    check(40<=number(length,"distance")<=6000,"Un secteur navigable mesure de 40 à 6 000 m")
    initial = length
    if operation:
        length += operation["meters"]
    p = option["pressure"]
    rnd = Random(str(station["seed"])+key)
    n = max(2,ceil(length/(35-2*p)))
    points = []
    center = 0
    for i in range(n+1):
        s = i*length/n
        center = max(-20,min(20,center+rnd.randint(-8,8))) if i else 0
        width = rnd.randint(18,23)+(2 if p<=1 else 0)
        left,right = center-width,center+width
        kind = "water"
        pos,half = center,0
        passages = [(left,right)]
        if i and i<n:
            if i%3==1:
                kind = "goal"
                half = 6.8-.35*p
                pos += rnd.randint(-8,8)
                passages = [(pos-half,pos+half)]
            elif i%3==2:
                kind = "gate"
                half = 10.5-.85*p
                pos += rnd.randint(-7,7)
                passages = [(pos-half,pos+half)]
            elif p>=2:
                kind = "wreck"
                half = 4+p*.5
                pos += rnd.randint(-4,4)
                passages = [(left,pos-half),(pos+half,right)]
            elif i%6==3:
                kind = "aid"
                pos += rnd.choice([-10,10])
                half = 4
        mode = operation["mode"] if operation and s>initial else None
        radio = None
        if mode and 0<i<n:
            if mode=="radio" and kind=="goal":
                radio = (i//3+station["seed"])%2
            if mode=="slalom" and kind!="goal":
                kind = "gate"
                half = 6.8
                pos = center+(8 if i%2 else -8)
                passages = [(pos-half,pos+half)]
            if mode=="escorte":
                # La vedette guide un canot décalé à tribord de quatre mètres.
                if kind in ("goal","gate"):
                    half = max(6.7,half)
                    passages = [(pos-half,pos+half)]
                passages = [(a,b-4) for a,b in passages]
        if mode=="escorte" and i==n:
            passages = [(left,right-4)]
        points.append(dict(s=s,x=center,w=width,kind=kind,pos=pos,half=half,passages=passages,
                           mode=mode,radio=radio))
    path,fail = witness(points,speed,lateral,radius)
    return dict(length=length,pressure=p,description=option["action"],rows=points,
                path=path,blocked_m=fail,planned_s=option["active_s"] if not operation else 0,
                initial_m=initial,operation=operation)


def compile_course(data, mission, operations=None):
    fields(data,"mission build lateral_mps hull_m stations","","Navigation")
    check(named(data["build"]) and named(data["mission"]),"Révision et fichier de mission attendus")
    speed,fast = (number(mission[k],k,True) for k in ("speed","fast_speed"))
    lateral = number(data["lateral_mps"],"lateral_mps",True)
    radius = number(data["hull_m"],"hull_m",True)
    check(mission["unit"]=="m" and .5<=speed<=fast<=40 and .5<=lateral<=40 and .3<=radius<=5,
          "Vitesses en m/s, distance en mètres et demi-largeur de coque entre 0,3 et 5 m")
    catalog = data["stations"]
    check(isinstance(catalog,dict),"Table des escales attendue")
    result = expedition.audit(mission)
    if result["issues"]:
        return finish(mission["name"],result["issues"])
    stages = {s["id"]:s for s in mission["stages"]}
    check(stages.keys()==catalog.keys(),"Il faut une escale par étape de la mission")
    if operations is not None:
        check(isinstance(operations,dict) and operations.keys()==catalog.keys(),"Une opération par escale requise")
        for key,o in operations.items():
            fields(o,"meters mode brief","",key)
            integer(o["meters"],"meters",100,3000)
            check(o["mode"] in ("sonar","slalom","escorte","radio") and named(o["brief"]),
                  "Opération inconnue • "+key)
    check(all(k not in ("__proto__","constructor","prototype") for k in stages),"Identifiant réservé")
    water,issues = {},[]
    for key,station in catalog.items():
        fields(station,"theme game title task cargo seed","",key)
        check(station["theme"] in ("phare","salines","usine","port","epaves","tunnel") and
              station["game"] in ("radio","charge","treuil","reseau") and
              all(named(station[k]) for k in ("title","task","cargo")), "Escale invalide • "+key)
        integer(station["seed"],"seed")
        options = {"main":stages[key]}
        if "escape" in stages[key]:
            options["escape"] = stages[key]["escape"]
        for b in mission["rewards"]:
            if key==b["target"]:
                options["unlock"] = b["unlock"]
            if key==b["at"]:
                # Une annexe forme un trajet complet entre deux escales, avec retour inclus.
                options["side:"+b["id"]] = b
        water[key] = {}
        for variant,option in options.items():
            op = operations[key] if operations and not variant.startswith("side:") else None
            track = generate(station,option,variant,fast,lateral,radius,op)
            water[key][variant] = track
            if track["path"] is None:
                issues.append(dict(code="CHANNEL_BLOCKED",detail=f"{key} • {variant} • {track['blocked_m']:.1f} m"))
    formats = []
    for f,t in zip(result["formats"],mission["targets"]):
        ids = [row["id"] for row in f["timeline"]]
        items = [b for b in mission["rewards"] if b["at"] in ids and b["target"] in ids]
        # Le meilleur gain en pilotage peut différer de celui du modèle d’interaction.
        best = {k:min((v for v in water[k] if v in ("main","escape")),
                      key=lambda v:water[k][v]["length"]) for k in ids}
        extras = []
        for b in items:
            k = b["target"]
            if b["distance"]+water[k]["unlock"]["length"] < water[k][best[k]]["length"]:
                best[k] = "unlock"
                extras.append(b)
        schedule = []
        for k in ids:
            schedule.append([k,best[k]])
            schedule.extend([k,"side:"+b["id"]] for b in extras if b["at"]==k)
        minimum = sum(water[k][v]["length"] for k,v in schedule)
        distance = sum(water[k]["main"]["length"] for k in ids)
        formats.append(dict(minutes=f["minutes"],ids=ids,distance=distance,rewards=items,
                            active_s=f["active_s"],fast_s=f["fast_s"],min_fast_s=t["min_fast_s"],
                            min_main_s=t["minutes"]*60-t["tolerance_s"],schedule=schedule,
                            fastest_m=minimum,pilot_s=minimum/fast,
                            gap_s=max(0,t["min_fast_s"]-minimum/fast)))
    payload = dict(name=result["name"],build=data["build"],rules=2,water=water,stations=catalog,
                   stages=stages,formats=formats,speed=speed,fast=fast,radius=radius,lateral=lateral)
    encoded = json.dumps(payload,allow_nan=False,sort_keys=True,separators=(",",":"))
    payload["version"] = sha256(encoded.encode()).hexdigest()[:20]
    return finish(result["name"],issues,course=payload)


def assemble(path):
    path = Path(path).resolve()
    data = review.read(path)
    check(isinstance(data,dict),"Manifeste attendu")
    operations = None
    if "base" in data:
        fields(data,"base build operations","","Extension")
        check(isinstance(data["operations"],dict),"Opérations attendues")
        operations = data["operations"]
        base = review.load(path.parent,data["base"])
        check(isinstance(base,dict) and data["build"]!=base.get("build"),"Révision distincte requise")
        path = (path.parent/data["base"]).resolve()
        data = dict(base,build=data["build"])
    mission = review.load(path.parent,data.get("mission"))
    expedition.validate(mission)
    return compile_course(data,mission,operations)


def page(r):
    check(not r["issues"],"Trajet non validé")
    here = Path(__file__).parent
    template = (here/"voyage_view.html").read_text(encoding="utf-8")
    engine = (here/"voyage_engine.js").read_text(encoding="utf-8")
    graphics = (here/"voyage_art.js").read_text(encoding="utf-8")
    data = json.dumps(r["course"],allow_nan=False,separators=(",",":"),ensure_ascii=True)
    safe = data.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return template.replace("__ENGINE__",engine).replace("__ART__",graphics).replace("__COURSE__",safe)


def render(r):
    if r["issues"]:
        return "\n".join(f"{e['code']} • {e['detail']}" for e in r["issues"])
    return "\n".join(f"{f['minutes']} min • {len(f['ids'])} étapes • {f['distance']} m • "
                     f"pilotage direct minimal {f['pilot_s']:.1f} s • au moins {f['gap_s']:.1f} s "
                     "d’actions à vérifier pour le plancher rapide" for f in r["course"]["formats"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--html",type=Path)
    parser.add_argument("--json",action="store_true")
    args = parser.parse_args()
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        r = assemble(args.manifest)
        if args.html and not r["issues"]:
            html = page(r)
            with args.html.open("x",encoding="utf-8",newline="\n") as out:
                out.write(html)
        print(json.dumps(r,ensure_ascii=False,allow_nan=False) if args.json else render(r))
        return int(bool(r["issues"]))
    except (OSError,ValueError,ArithmeticError,RecursionError) as exc:
        print(f"Navigation interrompue • {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
