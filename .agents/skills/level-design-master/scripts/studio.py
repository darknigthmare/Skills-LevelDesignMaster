"""Construire un dossier de répétition autonome à partir de plans locaux validés."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

import blockout
import crisis
import crisis_html
import director
import dressing
import expedition
import export_blockout
import life_html
import partners
import review
import routines
import storeys
import studio_html
from audit import check, fields, named
from design_cli import finish


def assemble(manifest, project=None):
    source = Path(manifest).resolve()
    root = source.parent
    data = review.read(source)
    keys = "expedition storeys dressing routines crisis director partners"
    fields(data,"name mode "+keys,"transmission samples","Atelier")
    check(named(data["name"]) and data["mode"] in ("example","project"),"Nom et mode requis")
    samples = data.get("samples",{})
    inputs = {k:review.load(root,data[k]) for k in keys.split() if k!="director"}
    check(isinstance(samples,dict) and all(named(v) and v in ("play","space","life","crisis")
          for v in samples.values()),"Étude de secteur inconnue")
    issues, reports = [],{}
    def record(key, report):
        reports[key] = report
        for issue in report["issues"]:
            issues.append(dict(tool=key,**issue))
    for k,module in (("expedition",expedition),("storeys",storeys),("dressing",dressing),("crisis",crisis)):
        record(k,module.audit(inputs[k]))
    check(samples.keys() <= {s["id"] for s in inputs["expedition"]["stages"]},"Secteur de mission inconnu")
    if not reports["dressing"]["issues"]:
        record("routines",routines.audit(inputs["routines"],reports["dressing"]))
    refs = review.load(root,data["director"])
    fields(refs,"layout bots policy","","Direction")
    original, bots = (review.load((root/data["director"]).resolve().parent,refs[k]) for k in ("layout","bots"))
    record("director",director.optimize(original,bots,refs["policy"]))
    draft = reports["director"]["revised"]
    if draft is not None:
        handoff = review.load(root,data["transmission"]) if "transmission" in data else None
        record("partners",partners.prepare(project if project else root,inputs["partners"],draft,handoff))
    return finish(data["name"],issues,mode=data["mode"],reports=reports,samples=samples)


def export(report, directory):
    check(not report["issues"],"Export suspendu tant que des écarts subsistent")
    directory = Path(directory).absolute()
    check(not directory.exists() and directory.parent.is_dir(),"Choisir un nouveau dossier dans un répertoire existant")
    r = report["reports"]
    draft = r["director"]["revised"]
    # Construire toutes les sorties dans le même volume avant de présenter le dossier.
    with tempfile.TemporaryDirectory(dir=directory.parent) as stage:
        dst = Path(stage)/"result"
        dst.mkdir()
        def write(name, data):
            with (dst/name).open("x", encoding="utf-8",newline="\n") as f:
                if isinstance(data,str):
                    f.write(data)
                else:
                    json.dump(data,f,ensure_ascii=False,allow_nan=False,indent=2)
        layout = export_blockout.export(draft,dst/"secteur")
        check(layout["complete"] and not layout["issues"],"La maquette finale ne passe plus le contrôle")
        views = dict(crisis=crisis_html.page(r["crisis"]),
                     life=life_html.page(r["dressing"],r["routines"]),
                     play=export_blockout.preview(layout))
        write("index.html",studio_html.page(report,layout,views))
        write("crise.html",views["crisis"])
        write("personnel.html",views["life"])
        write("etages.obj",storeys.obj(r["storeys"]))
        write("plan.json",draft)
        write("passages.json",r["partners"]["contract"])
        for key,data in r.items():
            write(key+".json",data)
        check(not directory.exists(),"Destination utilisée pendant la génération")
        dst.rename(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--project",type=Path,help="Racine du jeu pour détecter les outils facultatifs")
    args = parser.parse_args()
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        r = assemble(args.manifest,args.project)
        if r["issues"]:
            for i in r["issues"]:
                print(f"{i['tool']} • {i['code']} • {i['detail']}")
            return 1
        export(r,args.output)
        print(expedition.render(r["reports"]["expedition"]))
        print(director.render(r["reports"]["director"]))
        print(f"Atelier • {args.output/'index.html'}")
        return 0
    except (OSError,ValueError,ArithmeticError,RecursionError) as err:
        print(f"Atelier interrompu • {err}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
