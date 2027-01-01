"""Comparer deux journaux de parcours au même périmètre et avec les mêmes seuils."""

import argparse
import json
from pathlib import Path
import sys
from statistics import median

import logbook
import review
import voyage
from audit import check
from design_cli import finish
from review_html import STYLE, e, fmt, table


def summarize(attempts, profile):
    wins = [a for a in attempts if a["outcome"]=="completed"]
    if not wins:
        return dict(total=len(attempts),wins=0,time_ms=None,overhead_ms=None,actions=None)
    score = (min(a["active_ms"] for a in wins) if profile=="direct"
             else median(a["main_ms"] for a in wins))
    return dict(total=len(attempts),wins=len(wins),time_ms=score,
                overhead_ms=median(a["other_ms"]+a["replay_ms"] for a in wins),
                actions=median(sum(s["work_ms"] for s in a["sectors"]) for a in wins))


def compare(before, old_log, after, new_log):
    for k in ("name","speed","fast","lateral","radius","rules"):
        check(before[k]==after[k],"Contrat de déplacement ou mission modifiés • "+k)
    check(before["version"]!=after["version"] and before["build"]!=after["build"],
          "Comparer deux révisions identifiées séparément")
    a,b = (logbook.audit(c,t) for c,t in ((before,old_log),(after,new_log)))
    old,new = ({f["minutes"]:f for f in c["formats"]} for c in (before,after))
    check(old.keys()==new.keys(),"Formats ajoutés ou retirés")
    for minutes,f in new.items():
        check(all(old[minutes][k]==f[k] for k in ("min_main_s","min_fast_s","ids","active_s")),
              f"Cibles ou escales modifiées • {minutes} min")
    def index(r):
        data = {}
        for attempt in r["attempts"]:
            key = tuple(attempt[k] for k in ("minutes","profile","source"))
            data.setdefault(key,[]).append(attempt)
        return data
    left,right = index(a),index(b)
    check(left.keys()==right.keys(),"Comparer les mêmes sources, formats et profils")
    issues, rows = list(b["issues"]), []
    for key in sorted(right):
        minutes,profile,source = key
        past, now = summarize(left[key],profile),summarize(right[key],profile)
        label = f"{minutes} min • {logbook.PROFILES[profile]} • {logbook.SOURCES[source]}"
        if not past["wins"] or not now["wins"]:
            issues.append(dict(code="UNMATCHED",detail=label+" • arrivée manquante"))
        elif now["wins"]*past["total"]<past["wins"]*now["total"]:
            issues.append(dict(code="LOSS",detail=label+" • baisse du taux de réussite"))
        if past["time_ms"] and now["time_ms"] and now["time_ms"]<past["time_ms"]:
            issues.append(dict(code="SHORTER",detail=label+" • examiner le raccourcissement"))
        if source=="bot":
            check(len(left[key])==len(right[key])==1,"Un seul essai déterministe par parcours et révision")
        target = new[minutes]["min_main_s" if profile=="discovery" else "min_fast_s"]
        rows.append(dict(label=label,minutes=minutes,profile=profile,source=source,before=past,after=now,
                         target_s=target if profile!="exploration" else None,
                         prior_m=old[minutes]["distance"],current_m=new[minutes]["distance"]))
    # Une comparaison de tous les robots doit contenir les deux profils de chaque format.
    if any(key[2]=="bot" for key in right):
        for minutes in new:
            for profile in ("direct","discovery"):
                if (minutes,profile,"bot") not in right:
                    issues.append(dict(code="MISSING_TRIAL",detail=f"{minutes} min • {profile}"))
    return finish(after["name"],issues,rows=rows,before=before["build"],after=after["build"],
                  prior_issues=a["issues"],players=b["new_player_discoveries"])


def page(r):
    def time(ms):
        return fmt(ms/1000) if ms is not None else "—"
    def alerts(title,issues):
        return ("<h3>"+title+"</h3>"+("<ul>"+"".join("<li>"+e(i["code"])+" • "+e(i["detail"])+
                "</li>" for i in issues)+"</ul>" if issues else "<p>Aucune alerte sur les seuils contrôlés.</p>"))
    body = []
    for minutes in sorted({i["minutes"] for i in r["rows"]}):
        rows = [i for i in r["rows"] if i["minutes"]==minutes]
        item = rows[0]
        body.append(f'<section><div><h2>{minutes} minutes</h2><small>Trajet principal • '
                    f'{item["prior_m"]} → {item["current_m"]} m</small></div>')
        body.append(table(["Profil","Avant","Après","Seuil","Interventions¹","Arrivées après"],
                          [(i["label"],time(i["before"]["time_ms"]),time(i["after"]["time_ms"]),
                            fmt(i["target_s"]),time(i["after"]["actions"]),
                            f'{i["after"]["wins"]}/{i["after"]["total"]}') for i in rows]))
        body.append("</section>")
    return ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width, initial-scale=1"><title>Comparaison des traversées</title><style>'+
            STYLE+'</style></head><body><header><div><b>'+e(r["before"])+' → '+e(r["after"])+
            '</b><h1>'+e(r["name"])+'</h1><p>'+str(r["players"])+
            ' découverte(s) terminée(s) déclarée(s) par de nouveaux joueurs sur la version finale.</p></div></header>'
            '<main><section><h2>Comment lire les mesures</h2><p>Le profil direct mesure le meilleur temps utile '
            'avec les détours nécessaires. Les autres profils indiquent la médiane principale. Les reprises et '
            'attentes sont déduites. Les robots connaissent les accès et ne prennent aucun temps de réflexion. '
            'Les temps humains restent à mesurer séparément.</p></section>'+
            ''.join(body)+'<section>'+alerts("Après modification",r["issues"])+
            alerts("Avant modification",r["prior_issues"])+'</section><footer>¹ Médiane des interventions '
            'de toutes les escales achevées par partie terminée, annexes comprises. Vérifier la lisibilité, '
            'la variété et la difficulté avec des joueurs sur cette version.</footer></main></body></html>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("before","old_log","after","new_log"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--html",type=Path)
    args = parser.parse_args()
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        a,b = voyage.assemble(args.before),voyage.assemble(args.after)
        check(not a["issues"] and not b["issues"],"Trajet impossible, contrôler les deux exports")
        result = compare(a["course"],review.read(args.old_log),b["course"],review.read(args.new_log))
        if args.html:
            with args.html.open("x",encoding="utf-8",newline="\n") as out:
                out.write(page(result))
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))
        return int(bool(result["issues"]))
    except (OSError,ValueError,ArithmeticError,RecursionError) as exc:
        print(f"Comparaison impossible • {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
