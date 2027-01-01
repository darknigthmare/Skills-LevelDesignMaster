"""Rapports textuels et atelier hors ligne du générateur de missions."""

import json
from pathlib import Path
import crisis
import dressing
import routines
from review_html import e, fmt, table


def details(key,r):
    if key=="expedition":
        lines = [(str(a["minutes"])+" min",len(a["timeline"]),str(a["distance"])+" "+r["unit"],
                  fmt(a["active_s"]),fmt(a["fast_s"]),a["decisions"]) for a in r["formats"]]
        return table(["Format","Étapes","Distance","Principal","Rapide","Choix"],lines)
    if key=="storeys":
        def time(v):
            return f"{v['time_s']:.2f} s" if v else "Inaccessible"
        return (f'<p>{len(r["levels"])} niveaux • {len(r["scales"])} gabarits comparés • '
                f'{len(r["unverified"])} sans référence</p>' +
                table(["Profil","En service","En panne"],[(k,time(v["normal"]),time(v["outage"]))
                for k,v in r["routes"].items()]))
    if key=="agentsim":
        return table(["Profil","Pas","Temps","Expositions","Sortie complète"],[
            (v["id"],v["steps"],fmt(v["time_ms"]/1000),v["exposed_steps"],
             "Oui" if v["arrived"] and not v["missing"] else "Non") for v in r["runs"]])
    module = {"routines":routines,"dressing":dressing,"crisis":crisis}[key]
    return "".join("<p>"+e(s)+"</p>" for s in module.render(r).splitlines())


def page(report, layout, views):
    r = report["reports"]
    direct = r["director"]
    def bots(phase):
        rows = direct[phase]["bots"]["runs"]
        return [{k:row[k] for k in ("id","steps","time_ms","exposed_steps","path","arrived","missing")} for row in rows]
    data = dict(name=report["name"],mode=report["mode"],samples=report["samples"],mission=r["expedition"],
                plans=views,space=r["storeys"],partners=r["partners"]["partners"],grid=layout["grid"],
                rooms=layout["sections"],before=bots("before"),after=bots("after"),cost=direct["cost"],
                changes=direct["edits"],validation=direct["validation"],trials=len(direct["trials"]),props=len(layout["props"]),
                enemies=len(layout["enemies"]),alerts=direct["before"]["issues"])
    payload = json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(",",":"))
    safe = payload.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return Path(__file__).with_name("studio_view.html").read_text(encoding="utf-8").replace("__STUDIO__",safe)
