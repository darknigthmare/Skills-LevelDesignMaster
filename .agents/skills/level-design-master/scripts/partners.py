"""Préparer les échanges locaux et confronter un trajet narratif au plan des salles."""

import argparse
from collections import defaultdict, deque
import json
from pathlib import Path
import re
import stat
import sys

from audit import check, fields, named, unique
from design_cli import finish

TOOLS = {
    "quest-story-makers": ("story", "Vérifier les actes, les états et les passages promis.",
                           "Comparer les étapes à la partie. Rejouer le contrat avec liaisons.py."),
    "nextgen-contextual-tech": ("tech", "Une cible technique et un risque de charge sont déclarés.",
                                "Profils de temps, mémoire et chargement avant et après correction."),
    "fidelity-followers": ("reference", "Une référence explicite contraint la réalisation.",
                           "Écarts documentés avec preuves et éléments laissés libres."),
    "earth-centralisations": ("geography", "Le projet requiert un socle géographique.",
                              "Coordonnées, unités, provenance et raccords de terrain vérifiables."),
    "gamefactory-3a": ("prototype", "Une boucle jouable doit être éprouvée.",
                       "Prototype limité au périmètre et essai de la condition de réussite."),
    "img2threejs": ("object", "Un objet 3D référencé est prévu dans Three.js.",
                    "Gabarit du modèle chargé, silhouettes et points de contact."),
    "sprite-forge": ("sprites", "Des éléments en deux dimensions sont prévus.",
                     "Atlas, pivots, dimensions et contrôle en jeu aux échelles cibles."),
}
SPRITES = ("generate2dsprite", "generate2dmap", "codeart2d", "video2dsprite")
SHA = re.compile(r"[0-9a-fA-F]{40}")
PIN = re.compile(r"(?im)(?:^\s*[-*]?\s*(?:sha|commit|revision|révision|ref|pinned_sha)\s*[:=]\s*[`'\"]?|"
                 r"/(?:blob|tree)/)([0-9a-f]{40})(?![0-9a-f])")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def pointer(root, relative):
    path = root
    for part in relative.parts:
        path = path/part
        try:
            info = path.lstat()
        except (FileNotFoundError, NotADirectoryError):
            return None
        check(not stat.S_ISLNK(info.st_mode) and not getattr(info,"st_file_attributes",0) &
              stat.FILE_ATTRIBUTE_REPARSE_POINT, "Lien ou jonction")
    check(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= 262144, "Fichier absent, vide ou trop grand")
    text = path.read_text(encoding="utf-8-sig")
    check(text.strip(), "Fichier vide")
    if path.suffix == ".json":
        meta = json.loads(text,object_pairs_hook=unique)
        check(isinstance(meta,dict), "Métadonnées invalides")
        return {v.lower() for k,v in meta.items() if k in ("commit","sha","pinned_sha","revision","ref")
                and named(v) and SHA.fullmatch(v)}
    return {m.lower() for m in PIN.findall(text)}


def discover(root, key, revision, issues, sprite=None):
    names = ((sprite,) if sprite else SPRITES) if key=="sprite-forge" else (key,)
    paths = [Path(base)/"skills"/alias/"SKILL.md" for alias in names for base in (".agents",".claude")]
    paths.extend(Path(".ai-tools")/alias/"source.json" for alias in names)
    refs, found = set(), []
    if revision is not None:
        check(named(revision) and SHA.fullmatch(revision), "Révision attendue sur 40 chiffres hexadécimaux")
        refs.add(revision.lower())
    for path in paths:
        try:
            pins = pointer(root,path)
        except (ValueError,OSError,RecursionError):
            issues.append(dict(code="POINTER_UNREADABLE",detail=path.as_posix()))
            continue
        if pins is not None:
            refs.update(pins)
            found.append(path.as_posix())
    if len(refs)>1:
        issues.append(dict(code="REVISION_CONFLICT",detail=key+" • révisions discordantes"))
    return found, sorted(refs)


def names(items, valid=None):
    check(isinstance(items,list) and all(named(v) and (valid is None or v in valid) for v in items)
          and len(set(items))==len(items), "Liste d’identifiants inconnus ou répétés")
    return set(items)


def structure(plan):
    check(isinstance(plan,dict), "Plan invalide")
    rooms, goals = plan.get("rooms"),plan.get("goals",{})
    check(isinstance(rooms,dict) and 1<=len(rooms)<=256 and isinstance(goals,dict) and len(goals)<=16
          and all(map(named,[*rooms,*goals])), "Salles ou objectifs invalides")
    check(all(named(plan.get(k)) and plan[k] in rooms for k in ("start","exit")), "Départ et sortie requis")
    graph,points = defaultdict(list),defaultdict(set)
    for k,g in goals.items():
        check(isinstance(g,dict) and named(g.get("room")) and g["room"] in rooms, "Emplacement d’objectif invalide")
        points[g["room"]].add(k)
    links = plan.get("links")
    check(isinstance(links,list) and 1<=len(links)<=512,"Liste des liaisons invalide")
    for link in links:
        fields(link,"a b","needs alternative","Liaison")
        a,b = link["a"],link["b"]
        check(named(a) and named(b) and a in rooms and b in rooms,"Liaison inconnue")
        locks = names(link.get("needs",[]),goals)
        graph[a].append((b,locks))
        graph[b].append((a,locks))
    return rooms,goals,graph,points,names(plan.get("required",[]),goals)


def verify(plan, story, transmission, issues):
    rooms, goals, graph, points, required = structure(plan)
    start, end = plan["start"],plan["exit"]
    initial = names(story.get("acquired",[]),goals)
    contract = dict(acquis=sorted(initial),passages=[])
    rooms_map, facts = story.get("scene_rooms",{}), story.get("fact_goals",{})
    mandatory = names(story.get("required_scenes",[]))
    for mapping, allowed in ((rooms_map,rooms),(facts,goals)):
        check(isinstance(mapping,dict) and all(named(k) and named(v) and v in allowed
              for k,v in mapping.items()), "Correspondance inconnue")
    check(len(set(facts.values()))==len(facts), "Une seule correspondance par objectif")
    track, ignored = [],set()

    def flag(code, detail):
        issues.append(dict(code=code, detail=detail))

    def entry(label, room, acquired, absent, must):
        contract["passages"].append(dict(nom=label, salle=room, avec=sorted(acquired),
                                         sans=sorted(absent), obligatoire=must))

    def between(src,dst,owned,wanted,forbidden=None):
        # Seules les commandes annoncées par cette étape sont activables.
        first = (src,frozenset(owned))
        def prevent(state):
            return (forbidden is not None and state[0]==forbidden["salle"] and
                    state[1].issuperset(forbidden["avec"]) and state[1].isdisjoint(forbidden["sans"]))
        if prevent(first):
            return []
        q, parents = deque([first]), {first:None}
        while q:
            here,inventory = state = q.popleft()
            if here==dst and (inventory==wanted if wanted is not None else inventory>=required):
                result = []
                while state:
                    before = parents[state]
                    obtained = sorted(state[1]-before[1]) if before else []
                    result.append(dict(room=state[0],acquired=obtained))
                    state = before
                return result[::-1]
            if here==end and inventory>=required:
                continue
            available = points[here] if wanted is None else points[here]&wanted
            options = [(here,inventory|{k}) for k in sorted(available-inventory)] + [
                (nxt,inventory) for nxt,needs in graph[here] if inventory>=needs]
            for item in options:
                if item not in parents and not prevent(item):
                    if len(parents)>=50000:
                        flag("STORY_LIMIT","Limiter les états du plan")
                        return None
                    parents[item]=state
                    q.append(item)
        return []

    witness = between(start,end,initial,None)
    if witness==[]:
        flag("STORY_EXIT","Sortie impossible avec les objectifs requis")
    if transmission is None:
        for goal in sorted(required-initial):
            entry(goal,goals[goal]["room"],[goal],[],True)
        entry("Sortie",end,required,[],True)
        return contract,track,ignored,witness,{}
    check(isinstance(transmission,dict) and named(transmission.get("titre"))
          and isinstance(transmission.get("outils"),dict), "Transmission invalide")
    guide = transmission["outils"].get("level-design-master")
    check(isinstance(guide,dict) and isinstance(guide.get("demande"),dict), "Demande de niveau manquante")
    ask = guide["demande"]
    stages, sequence = transmission.get("etapes"), ask.get("salles")
    check(named(ask.get("trajet")) and isinstance(stages,list) and 1<=len(stages)<=128
          and isinstance(sequence,list) and len(sequence)==len(stages)+1 and all(map(named,sequence)),
          "Trajet incomplet ou liste de scènes invalide")
    if mandatory-set(sequence):
        flag("STORY_REQUIRED","Scènes absentes • "+", ".join(sorted(mandatory-set(sequence))))
    here = rooms_map.get(sequence[0],sequence[0])
    if here!=start:
        flag("STORY_START",f"Départ • {here} au lieu de {start}")
    if here in rooms:
        entry("Départ • "+sequence[0],here,initial,[],sequence[0] in mandatory)
    owned = initial.copy()
    for i,stage in enumerate(stages,1):
        fields(stage,"de action geste scene faits autres","","Étape")
        check(all(named(stage[k]) for k in ("de","action","geste","scene")), "Étape narrative invalide")
        names(stage["autres"])
        if [stage["de"],stage["scene"]]!=sequence[i-1:i+1]:
            flag("STORY_CHAIN",f"Étape {i} • scène incohérente avec le trajet")
        scene = stage["scene"]
        target = rooms_map.get(scene,scene)
        desired = initial.copy()
        for fact in names(stage["faits"]):
            goal = facts.get(fact,fact)
            if goal in goals:
                desired.add(goal)
            else:
                ignored.add(fact)
        if not owned<=desired:
            flag("STORY_RESET",f"Étape {i} • perte de commandes permanentes")
        path = []
        if target not in rooms or here not in rooms:
            flag("STORY_ROOM",f"Étape {i} • {here} → {target}")
        else:
            path = between(here,target,owned,desired)
            if path==[]:
                flag("STORY_BLOCKED",f"Étape {i} • {here} → {target} • {stage['action']}")
            entry(str(i)+" • "+scene,target,desired,set(facts.values())-desired,scene in mandatory)
        track.append(dict(action=stage["action"],scene=scene,path=path))
        here,owned = target,desired
    if story.get("complete",True) and (here!=end or not owned>=required):
        flag("STORY_END","Sortie non atteinte ou commandes requises manquantes")
    bypasses = {}
    required_entries = [p for p in contract["passages"] if p["obligatoire"]]
    check(len(required_entries)<=16,"Limiter le nombre de scènes obligatoires à 16")
    for passage in required_entries:
        bypass = between(start,end,initial,None,passage)
        if bypass:
            flag("STORY_BYPASS","Sortie sans la scène • "+passage["nom"])
            bypasses[passage["nom"]] = bypass
    return contract,track,ignored,witness,bypasses


def prepare(root, request, layout, transmission=None):
    root = Path(root).resolve(strict=True)
    check(root.is_dir(),"Racine de projet requise")
    fields(request,"name engine dimensions","story tech reference geography prototype object sprites revisions","Projet")
    check(named(request["name"]) and named(request["engine"]) and request["dimensions"] in ("2D","3D","2.5D"),
          "Nom, moteur et dimension requis")
    revisions = request.get("revisions",{})
    check(isinstance(revisions,dict) and revisions.keys()<=TOOLS.keys(),"Liste de révisions invalide")
    story = request.get("story",{})
    fields(story,"","acquired scene_rooms fact_goals required_scenes complete trajet","Scénario")
    check(type(story.get("complete",True)) is bool,"complete doit être booléen")
    issues, cards = [],{}
    contract,track,ignored,witness,bypasses = verify(layout,story,transmission,issues)
    check(isinstance(layout.get("name"),str), "Nom de plan attendu")
    extra = transmission["outils"] if transmission else {}
    for key,(slot,reason,expected) in TOOLS.items():
        forwarded = extra.get(key,{})
        check(isinstance(forwarded,dict), "Fiche transmise invalide")
        selected = slot in request or "demande" in forwarded
        demand = request.get(slot,forwarded.get("demande",{}))
        check(isinstance(demand,dict),"Fiche invalide • "+key)
        if slot=="story":
            selected = selected or transmission is not None
            demand = dict(trajet=extra["level-design-master"]["demande"]["trajet"] if transmission else
                          story.get("trajet",layout["name"]),salles=[p["salle"] for p in contract["passages"]]
                          if transmission else [x["room"] for x in witness or [] if not x["acquired"]],
                          objectifs=sorted(layout.get("goals",{})))
            check(named(demand["trajet"]), "Trajet requis")
        elif selected:
            required = {"tech":"cible risque controle","reference":"source preserver libre",
                        "geography":"zone echelle usage","prototype":"moteur genre direction entrees boucle perimetre reussite",
                        "object":"nom dimensions pieces controle","sprites":"type usage echelle"}[slot]
            check(all(named(demand.get(k)) for k in required.split()),"Champ manquant • "+slot)
            # Ne jamais reprendre les métadonnées étrangères au besoin déclaré.
            allowed = required.split()+(["image"] if slot=="object" else [])
            demand = {k:demand[k] for k in allowed if named(demand.get(k))}
        why = reason if selected else "Aucun besoin déclaré pour ce périmètre."
        if slot=="object" and selected and request["engine"].lower().replace(".","")!="threejs":
            selected,why = False,"Le moteur déclaré ne cible pas Three.js."
        if slot=="sprites" and selected:
            check(demand["type"] in SPRITES,"Filière de sprite inconnue")
        pointers,pins = discover(root,key,revisions.get(key),issues,
                                 demand.get("type") if slot=="sprites" and selected else None)
        status = "inactive"
        if selected:
            status = "pointer" if pointers else "missing"
            if slot=="object" and not named(demand.get("image")):
                status = "needs_image"
            if len(pins)>1:
                status = "conflict"
        cards[key] = dict(selected=selected,status=status,reason=why,pointers=pointers,
                          revision=pins[0] if len(pins)==1 else None,
                          request=demand if selected else None,expected=expected)
    return finish(request["name"],issues,partners=cards,contract=contract,steps=track,
                  unmapped_facts=sorted(ignored),layout=layout["name"],witness=witness,bypasses=bypasses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request",type=Path)
    parser.add_argument("layout",type=Path)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--transmission",type=Path)
    parser.add_argument("--contract",type=Path)
    parser.add_argument("--json",action="store_true",help="La sortie standard est toujours en JSON")
    args = parser.parse_args()
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        r = prepare(args.root,read(args.request),read(args.layout),
                    read(args.transmission) if args.transmission else None)
        out = json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False)
        if not r["issues"] and args.contract:
            with args.contract.open("x",encoding="utf-8") as f:
                json.dump(r["contract"],f,ensure_ascii=False,indent=2)
        print(out)
        return int(bool(r["issues"]))
    except (ValueError,OSError,RecursionError,ArithmeticError) as err:
        print(f"Entrée invalide • {err}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
