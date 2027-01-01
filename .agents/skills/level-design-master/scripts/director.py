"""Corriger une maquette dans le périmètre autorisé, puis la rejouer avant toute écriture."""

import argparse
from copy import deepcopy
from itertools import combinations
import json
import os
from pathlib import Path
import sys
import tempfile

import agentsim
import blockout
from audit import check, fields, named
from design_cli import finish, integer


def validate(spec, policy):
    fields(policy, "budget edits", "validation_seeds", "Périmètre des corrections")
    integer(policy["budget"], "budget", 0)
    edits = policy["edits"]
    check(isinstance(edits,list) and 1 <= len(edits) <= 5, "Entre 1 et 5 lots de modifications")
    ids, used = set(), set()
    for e in edits:
        fields(e,"id cost","boards lock move","Correction")
        check(named(e["id"]) and e["id"] not in ids, "Nom de lot manquant ou répété")
        ids.add(e["id"])
        integer(e["cost"], "cost", 1)
        check(len(e)==3,"Chaque lot doit indiquer une intervention")
        if "boards" in e:
            rooms = e["boards"]
            check(isinstance(rooms,list) and rooms and all(named(k) and k in spec["rooms"] for k in rooms)
                  and len(set(rooms))==len(rooms), "Salles de signalétique invalides")
            markers = {("plan",k) for k in rooms}
        elif "lock" in e:
            edge = e["lock"]
            fields(edge, "a b key","","Verrou")
            a,b,k = (edge[p] for p in ("a","b","key"))
            check(all(named(i) for i in (a,b,k)) and k in spec["goals"] and any(
                {a,b}=={l["a"],l["b"]} for l in spec["links"]), "Liaison ou commande inconnue")
            markers = {("porte",*sorted([a,b]),k)}
        else:
            m = e["move"]
            fields(m,"key room at","","Déplacement")
            check(named(m["key"]) and m["key"] in spec["goals"] and named(m["room"]) and
                  m["room"] in spec["rooms"], "Commande ou salle inconnue")
            blockout.point(m["at"],*spec["size"],"at")
            markers = {("commande",m["key"])}
        check(used.isdisjoint(markers), "Interventions concurrentes dans plusieurs lots")
        used.update(markers)


def apply_edits(layout, edits):
    draft = deepcopy(layout)
    for e in edits:
        for k in e.get("boards", []):
            draft["rooms"][k]["map_board"] = True
        if "lock" in e:
            lock = e["lock"]
            for edge in draft["links"]:
                if {edge["a"],edge["b"]}=={lock["a"],lock["b"]}:
                    keys = edge.setdefault("needs", [])
                    if lock["key"] not in keys:
                        keys.append(lock["key"])
        if "move" in e:
            m = e["move"]
            draft["goals"][m["key"]].update(room=m["room"],at=list(m["at"]))
    return draft


def measure(scene, config, baseline=None):
    bots = agentsim.simulate(scene,config)
    issues = scene["issues"] + bots["issues"]
    if baseline:
        for route in ("fastest","rush","compliant","stealth"):
            old, new = baseline[route], scene[route]
            if old and (not new or new["time_ms"] < old["time_ms"]):
                issues.append(dict(code="REGRESSION",detail="Parcours perdu ou raccourci • "+route))
        if (len(scene["props"]),len(scene["enemies"])) != (len(baseline["props"]),len(baseline["enemies"])):
            issues.append(dict(code="REGRESSION",detail="Nombre de décors ou d’ennemis modifié"))
    return dict(issues=issues,bots=bots,times_ms={k:scene[k]["time_ms"] if scene[k] else None
                for k in ("fastest","rush","compliant","stealth")},complete=scene["complete"])


def validation(scene, config):
    bots = agentsim.simulate(scene,config)
    rows = [r for r in bots["runs"] if r["id"].startswith("Découverte ")]
    return dict(issues=bots["issues"],median_ms=bots["median_ms"],success_pct=bots["success_pct"],
                longest=max(row["steps"] for row in rows),max_repeat_pct=bots["max_repeat_pct"],
                runs=[{k:v for k,v in row.items() if k not in ("path","session")} for row in rows])


def optimize(layout, config, policy):
    agentsim.validate(config)
    original = blockout.audit(layout)
    validate(layout,policy)
    control = None
    if "validation_seeds" in policy:
        control = dict(config,seeds=policy["validation_seeds"])
        agentsim.validate(control)
        check(set(config["seeds"]).isdisjoint(control["seeds"]),"Réserver des graines inédites à la validation")
    before = measure(original,config)
    trials = []
    def result(issues, draft=None, edits=(), after=None):
        test = None
        if draft and control:
            # Un seul essai indépendant. Ne pas réutiliser ces graines pour choisir un autre lot.
            previous = validation(original,control)
            current = validation(blockout.audit(draft),control) if edits else previous
            test = dict(before=previous,after=current)
            if current["issues"]:
                issues = [dict(code="VALIDATION_FAILED",detail="Contrôle indépendant en échec • "+
                               ", ".join(i["code"] for i in current["issues"]))]
                draft = None
        return finish(layout["name"],issues,before=before,after=after,edits=list(edits),
                      cost=sum(e["cost"] for e in edits),trials=trials,revised=draft,validation=test)
    if not before["issues"]:
        return result([],deepcopy(layout),after=before)
    if not before["complete"] or any(i["code"]=="BOT_LIMIT" for i in before["issues"]):
        return result([dict(code="INCOMPLETE",detail="Calcul incomplet, correction suspendue")])
    pool = policy["edits"]
    choices = [(sum(e["cost"] for e in c),c) for n in range(1,len(pool)+1) for c in combinations(pool,n)]
    for cost,batch in sorted(choices,key=lambda p:(p[0],len(p[1]),[e["id"] for e in p[1]])):
        if cost>policy["budget"]:
            break
        draft = apply_edits(layout,batch)
        if draft==layout:
            continue
        trial = dict(edits=[e["id"] for e in batch],cost=cost)
        trials.append(trial)
        if all("boards" in e for e in batch):
            # Seule la connaissance du plan change. Le rejeu final reconstruit toute la géométrie.
            if original["issues"]:
                trial["rejected"] = ["LAYOUT_UNCHANGED"]
                continue
            scene = dict(original,sections={k:dict(v,map_board=draft["rooms"][k].get("map_board",False))
                                           for k,v in original["sections"].items()})
        else:
            try:
                scene = blockout.audit(draft)
            except ValueError as exc:
                trial.update(rejected=["INVALID_EDIT"],reason=str(exc))
                continue
        if scene["issues"] or not scene["complete"]:
            trial["rejected"] = [i["code"] for i in scene["issues"]] or ["INCOMPLETE"]
            continue
        after = measure(scene,config,original)
        trial["rejected"] = [i["code"] for i in after["issues"]]
        if after["issues"]:
            continue
        verified = measure(blockout.audit(draft),config,original)
        check(verified==after and verified["complete"],"Résultat non reproductible")
        return result([],draft,batch,verified)
    return result([dict(code="NO_REPAIR",detail="Aucun lot autorisé ne satisfait tous les contrôles")])

def replace(path, initial, draft):
    """Sauvegarde exclusive. Refus si la source a changé pendant les essais."""
    path = Path(path)
    check(path.is_file() and not path.is_symlink() and path.read_bytes()==initial, "Le plan a changé")
    backup = path.with_suffix(path.suffix+".bak")
    payload = (json.dumps(draft,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    out = backup.open("xb")
    try:
        with out:
            out.write(initial)
    except OSError:
        backup.unlink(missing_ok=True)
        raise
    name = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
            name = Path(tmp.name)
            tmp.write(payload)
        os.chmod(name,path.stat().st_mode)
        check(path.read_bytes()==initial and backup.read_bytes()==initial,"Modification concurrente")
        os.replace(name,path)
    finally:
        if name is not None:
            name.unlink(missing_ok=True)
    return backup


def solve(path, write=False, output=None):
    import review
    path = Path(path).resolve()
    data = review.read(path)
    fields(data,"layout bots policy","","Direction")
    bots = review.load(path.parent,data["bots"])
    layout = review.load(path.parent,data["layout"])
    target = path.parent/data["layout"]
    check(not target.is_symlink() and target.resolve().parent==path.parent, "Plan voisin direct attendu")
    initial = target.read_bytes()
    check(json.loads(initial.decode("utf-8-sig"))==layout,"Plan modifié pendant la lecture")
    r = optimize(layout,bots,data["policy"])
    if not r["issues"]:
        if output:
            with Path(output).open("x", encoding="utf-8",newline="\n") as out:
                json.dump(r["revised"],out,indent=2,ensure_ascii=False,allow_nan=False)
        elif write and r["edits"]:
            r["backup"] = replace(target,initial,r["revised"]).name
    return r


def render(r):
    lines = ["Départ • "+", ".join(i["code"] for i in r["before"]["issues"] or [dict(code="conforme au modèle")])]
    lines += [f"{len(r['trials'])} essais • coût {r['cost']}"]
    for e in r["edits"]:
        lines.append(e["id"]+" • "+json.dumps({k:v for k,v in e.items() if k not in ("id","cost")},ensure_ascii=False))
    if r["after"]:
        lines.append(agentsim.render(r["after"]["bots"]))
    if "backup" in r:
        lines.append("Copie originale • "+r["backup"])
    return "\n".join(lines+[i["detail"] for i in r["issues"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path)
    parser.add_argument("--json",action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--output",type=Path,help="Produire un nouveau plan")
    group.add_argument("--apply",action="store_true",help="Modifier le plan local et garder son original en .bak")
    args = parser.parse_args()
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        r = solve(args.plan,args.apply,args.output)
        print(json.dumps(r,ensure_ascii=False,allow_nan=False) if args.json else render(r))
        return int(bool(r["issues"]))
    except (OSError,ValueError,ArithmeticError,RecursionError) as exc:
        print(f"Correction suspendue • {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
