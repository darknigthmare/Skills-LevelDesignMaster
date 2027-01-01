"""Rejouer les contrôles d'un projet et comparer ses révisions. Python 3.9+."""

import argparse
import json
import math
import sys
from pathlib import Path, PureWindowsPath

import audit
import blockout
import defenders
import detours
import furniture
import lockroute
import benchmarks
import coop
import framing
import objectives
import reach
import rhythm
import sessions
import shifts
import traffic
import waves
import campaign
import cardturns
import cover
import extensions
import footprint
import gates
import parcels
import patrols
import scene
import streaming
import checkpoints
import choices
import clearance
import coverage_map
import economy
import encounters
import extraction
import grid
import jumps
import logistics
import openings
import pacing
import playtests
import population
import racing
import scope
import seeds
import sightlines
import spawns
import staging
import supplies
import traces
import world
import expedition
import storeys
import dressing
import routines
import crisis
import agentsim
import engagement
import pressure
import shortcuts
from audit import check, fields, named, number, unique

PRODUCTION = {"extensions": extensions,
              "footprint": footprint,
              "scene": scene,
              "campaign": campaign,
              "cover": cover,
              "patrols": patrols,
              "streaming": streaming,
              "gates": gates,
              "parcels": parcels,
              "cardturns": cardturns}
FIELD = {"sessions": sessions,
         "benchmarks": benchmarks,
         "objectives": objectives,
         "framing": framing,
         "traffic": traffic,
         "waves": waves,
         "shifts": shifts,
         "coop": coop,
         "reach": reach,
         "rhythm": rhythm}
PRODUCTION.update(FIELD)
PRODUCTION.update({"blockout": blockout,
                   "furniture": furniture,
                   "defenders": defenders,
                   "lockroute": lockroute,
                   "detours": detours})
PRODUCTION.update({"expedition": expedition, "storeys": storeys, "dressing": dressing,
                   "routines": routines, "crisis": crisis, "agentsim": agentsim})
PRODUCTION.update({"shortcuts":shortcuts, "pressure":pressure, "engagement":engagement})
GUIDANCE = {
    "shortcuts": "Rejouer les acquisitions et les transferts qui évitent un passage ou écourtent le trajet.",
    "pressure": "Observer le premier point de vue en surcharge. Vérifier les occultations, abris et temps de répit.",
    "engagement": "Comparer l’état et le coût de chaque option. Écarter les attentes qui recouvrent une action.",
    "expedition": "Revoir le secteur qui manque, le chemin rapide et le coût complet des détours.",
    "storeys": "Rejouer les liaisons rejetées avec les gabarits réels, ascenseur disponible puis en panne.",
    "dressing": "Vérifier la surface utile, les objets obligatoires et les accès à chaque poste.",
    "routines": "Rejouer les croisements et le premier retard sur le décor résolu.",
    "crisis": "Reprendre le premier état sans issue et contrôler le temps de réaction disponible.",
    "agentsim": "Rejouer la graine en échec. Contrôler le premier embranchement mal compris.",
    "blockout": "Examiner la première salle inaccessible ou l’hypothèse de vitesse. Vérifier les conditions des deux côtés de chaque porte.",
    "furniture": "Vérifier le support, les passages réservés et chaque point d’usage avant de réduire les quantités.",
    "defenders": "Rejouer la première exposition. Réexaminer angles, couvertures et quotas depuis les deux entrées.",
    "lockroute": "Rejouer le premier trajet qui contourne un objectif et examiner les pouvoirs acquis avant chaque verrou.",
    "detours": "Tester un autre support pour la commande et contrôler la part de trajet répétée après déplacement.",
    "sessions": "Rejouer les commandes consécutives sur la même cible. Vérifier si une autre décision est réellement nécessaire.",
    "benchmarks": "Vérifier la comparabilité des niveaux et observer les fins les plus courtes avant de changer la durée.",
    "objectives": "Déplacer le premier objectif trop proche sur un support disponible sur toutes les routes, puis les chronométrer de nouveau.",
    "framing": "Décaler les décors proposés, puis vérifier les objets et ennemis nouvellement visibles sur chaque format.",
    "traffic": "Tester l’instant de proximité minimale et rejouer le décalage sur toutes les trajectoires.",
    "waves": "Revoir les rôles encore présents et les accès disponibles à l’arrivée des renforts.",
    "shifts": "Essayer la première transition problématique avec les mêmes pouvoirs. Contrôler le sol, le retour et les objectifs.",
    "coop": "Rejouer l’étape bloquée avec le plus long déplacement, la latence et la durée de maintien.",
    "reach": "Reproduire le geste sur le profil le plus contraint et vérifier la correction commune avant de déplacer le contrôle.",
    "rhythm": "Essayer une autre main ou décaler une commande autour du premier appui impossible.",
    "extensions": "Comparer les contraintes sans solution et les coûts. Retester en priorité le trajet direct.",
    "footprint": "Suivre le tracé à pied. Vérifier la concentration des décisions et l’utilité de chaque retour.",
    "scene": "Vérifier la scène chargée, les coordonnées monde et les déclencheurs avant de déplacer les objets.",
    "campaign": "Reprendre la branche courte et le premier prérequis bloqué. Exclure les quêtes annexes.",
    "cover": "Tester la posture à l’arrivée et la continuité de la protection jusqu’à l’abri suivant.",
    "patrols": "Rejouer les limites des créneaux. Vérifier le refuge et la durée d’attente avant le prochain passage.",
    "streaming": "Avancer le chargement du secteur tardif, puis vérifier le chevauchement en mémoire sur le retour.",
    "gates": "Rejouer la première porte en défaut avec des relevés plus fréquents, puis tester le virage coupé.",
    "parcels": "Déplacer le premier bâtiment et essayer une autre orientation en conservant les accès.",
    "cardturns": "Vérifier le premier tour sans action légale, les cibles, le coût et les effets encore possibles.",
}
TOOLS = {"plan": audit.audit, "scope": scope.audit, "grid": grid.audit, "population": population.audit,
         "encounters": encounters.audit, "racing": racing.audit,
         "economy": economy.simulate, "choices": choices.audit, "sightlines": sightlines.audit,
         "world": world.audit, "coverage": coverage_map.audit, "supplies": supplies.audit,
         "pacing": pacing.audit, "checkpoints": checkpoints.audit, "seeds": seeds.audit,
         "openings": openings.audit, "jumps": jumps.audit, "clearance": clearance.audit,
         "staging": staging.audit, "spawns": spawns.audit, "extraction": extraction.audit,
         "logistics": logistics.audit}
TOOLS.update({key: module.audit for key, module in PRODUCTION.items()})
LABELS = {"plan": "Parcours", "scope": "Dimensions", "grid": "Passages", "population": "Implantation",
          "encounters": "Menaces", "racing": "Conduite", "economy": "Économie",
          "choices": "Décisions", "runs": "Parties", "traces": "Transitions",
          "comparison": "Régression", "sightlines": "Visibilité", "world": "Réseau d’activités",
          "coverage": "Couverture du sol", "supplies": "Approvisionnement",
          "pacing": "Rythme", "checkpoints": "Reprises", "seeds": "Génération",
          "openings": "Main de départ", "jumps": "Sauts", "clearance": "Déplacement 3D",
          "staging": "Placement", "spawns": "Départs multijoueurs",
          "extraction": "Extraction", "logistics": "Logistique"}
LABELS.update({"extensions": "Agrandissement",
               "footprint": "Espace parcouru",
               "scene": "Scène chargée",
               "campaign": "Campagne",
               "cover": "Abris",
               "patrols": "Patrouilles",
               "streaming": "Chargement du monde",
               "gates": "Portes de course",
               "parcels": "Parcelles",
               "cardturns": "Tours de cartes"})
LABELS.update({"sessions": "Sessions",
               "benchmarks": "Niveaux de référence",
               "objectives": "Répartition des objectifs",
               "framing": "Lisibilité à l’écran",
               "traffic": "Circulation",
               "waves": "Vagues de renforts",
               "shifts": "Changements de monde",
               "coop": "Coopération",
               "reach": "Gestes et portée",
               "rhythm": "Cadence des commandes"})
LABELS.update({"blockout": "Maquette complète",
               "furniture": "Mobilier",
               "defenders": "Postes de défense",
               "lockroute": "Parcours verrouillé",
               "detours": "Détours des objectifs"})
LABELS.update({"expedition":"Durée des missions", "storeys":"Étages et échelle", "dressing":"Décor fonctionnel",
               "routines":"Occupation et évacuation", "crisis":"Crise et conséquences", "agentsim":"Joueurs simulés"})
LABELS.update({"shortcuts":"Capacités et raccourcis","pressure":"Pression sur le parcours",
               "engagement":"Temps de jeu et décisions"})
ROUTES = {"main": "Découverte", "rush": "Direct", "explore": "Exploration"}

# Une première manipulation à tenter. Conserver tous les diagnostics avec leur contexte.
TRIAGE = [
    ("ROUTE_MISMATCH", "Recaler les relevés sur la même route. Retirer les attentes de l’horloge active."),
    ("UNSAFE_SAVE SAVE_STATE RETRY SAVE_GAP SAVE_BUDGET",
     "Recharger avant le pire échec. Contrôler l’état du monde et essayer un seuil sûr plus proche."),
    ("SEED_BLOCKED UNSTABLE MISSING_SEED TOO_FEW REPEATS FRAME MEMORY STALL NO_SAMPLE SEED_SHORT SEED_LONG CLONES DOMINANT",
     "Relancer les graines concernées avec la même version, le même équipement et les mêmes entrées."),
    ("LULL BURST PLATEAU NO_REST ROUTINE",
     "Rejouer l’intervalle signalé. Décaler une décision ou rendre une autre approche possible."),
    ("OPENING DRAW", "Séparer les outils des unités, puis comparer les mains avant et après correction."),
    ("TIMING HEIGHT RANGE SUPPORT COLLISION",
     "Mesurer l’impulsion et la réception avec le contrôleur du jeu. Vérifier la marge sous les obstacles."),
    ("HEADROOM POSTURE SLOPE STEP_DOWN STEP_UP TREAD",
     "Repasser avec la capsule réelle. Vérifier le palier où la posture doit changer, puis le trajet inverse."),
    ("NO_LAYOUT", "Examiner les emplacements écartés. Proposer un autre support sans empiéter sur les accès."),
    ("BOTTLENECK START_GAP EARLY_ACCESS LATE_ACCESS EARLY_HIT",
     "Chronométrer les deux départs vers l’enjeu et vérifier les issues de repli avant le premier tir."),
    ("LOCAL_OPTIONS NO_WINDOW SEAT_CONFLICT TIGHT_WINDOWS",
     "Rejouer les arrivées simultanées. Vérifier les places et le maintien ininterrompu avant fermeture."),
    ("BUFFER DEADLINE LATE_FIRST NO_DELIVERY RATE_CEILING STORE",
     "Suivre un lot jusqu’à sa livraison. Comparer les temps d’attente des ateliers et des véhicules."),
    ("RUN_MISMATCH TRACE_MISMATCH UNKNOWN_SAVE RESTORE",
     "Rejouer la reprise. Comparer les stocks, les objectifs et les temps avant et après le chargement."),
    ("SEARCH_LIMIT", "Isoler la phase coûteuse et vérifier ses états d’entrée avant de relancer la recherche."),
    ("MAIN_SHORT LOW_SHORT RUSH_SHORT MAIN_TOO_LONG",
     "Revoir le partage des phases, le raccourci et les actions fixes. Vérifier les cibles aux deux vitesses."),
    ("CAPACITY NO_PLACEMENT", "Vérifier la capacité et les emplacements disponibles avant la première rupture."),
    ("FRAGILE SHORTAGE OPTIONAL_DEPENDENCY",
     "Rejouer sans le détour. Placer les prises nécessaires avant la dépense et tester une réserve faible."),
    ("INSIDE EXPOSED MISSING_VIEW EARLY_REVEAL VISIBLE_CLUSTER USE_CLUSTER NO_USE",
     "Reprendre la caméra et la portée du joueur à ce poste. Tester séparément l’indice, l’interaction et le danger."),
    ("ISOLATED TRIPS GAP REFUGE CROWD VARIETY SHORTCUT SPARSE CUT_OFF EMPTY STACKED",
     "Rejouer depuis le secteur en défaut. Déplacer un point redondant puis vérifier le trajet et le retour."),
    ("NARROW PROP_BLOCK EXIT_BLOCKED SPAWN_BLOCKED DISCONNECTED FORBIDDEN RETREAT RETREAT_END NO_ACCESS",
     "Tester le gabarit réel à l’angle et dans le passage. Déplacer un obstacle à la fois et vérifier le retour."),
    ("TRAP UNWINNABLE NO_MOVE GOAL_MISSED NO_GUARANTEE",
     "Rejouer la première décision du témoin. Tester un recours accessible avec les ressources restantes."),
    ("NO_EXIT SOFTLOCK NO_LEGAL_ROUTE LOCKED_EDGE UNKNOWN_EDGE UNKNOWN_NODE NO_MODEL_EXIT INVALID_ROUTE",
     "Partir du dernier état accessible. Vérifier la connexion, ses conditions et la sortie depuis cet état."),
    ("BYPASS MISSED_OBJECTIVE MISSING_NEEDS FAST_RUN FAST_EDGE",
     "Rejouer le raccourci sans valider le premier jalon manquant. Contrôler le déclencheur réel de sortie."),
    ("WIDTH PASS BRAKING REACTION ENTRY_BRAKE",
     "Prendre le secteur à vitesse de course. Avancer le repère ou modifier la trajectoire puis retester le freinage."),
    ("BLOCKED NO_ANSWER NO_CUE PRESSURE RECOVERY ENERGY REST CONFLICT SHORT_CUE UNSAFE WAVE",
     "Rejouer le premier conflit avec la réserve minimale et les survivants. Vérifier les réponses encore possibles."),
    ("ANCHOR BUDGET NO_BUDGET NO_COMBAT_BUDGET OUTSIDE CONTEXT",
     "Revoir le rôle et le support des objets, la quantité utile et les accès de la zone concernée."),
    ("TIME_DROP REPEAT SHORT SMALL QUIET CLUSTER CLOSE RUSH WAIT OPTIONAL_IN_MAIN",
     "Localiser le temps manquant ou répété. Redistribuer les décisions et tester la route rapide avant tout habillage."),
    ("SAMPLE PLAYTEST UNFINISHED", "Observer une nouvelle partie à l’aveugle et noter le premier point d’hésitation."),
]


def first_check(issues):
    if not issues:
        return None
    if any(i["code"] == "SESSION_MISMATCH" for i in issues):
        return "SESSION_MISMATCH — Réconcilier les identifiants, profils et temps de chaque tentative avant de comparer les niveaux."
    for i in issues:
        if i["code"] in ("CHAPTER_TRAP", "CAMPAIGN_BLOCKED", "WRONG_SCENE", "MISSING_ANCHOR",
                          "PATH_ANCHOR", "CHAPTER_TIME", "PATH_LENGTH", "SHRUNK"):
            return f"{i['code']} — {GUIDANCE[i['tool']]}"
    if issues[0]["tool"] in GUIDANCE:
        return f"{issues[0]['code']} — {GUIDANCE[issues[0]['tool']]}"
    for codes, action in TRIAGE:
        match = next((i for i in issues if i["code"] in codes.split()), None)
        if match:
            if match["tool"] == "staging":
                action = "Examiner les emplacements écartés et les conflits. Tester un autre support avant de modifier les quantités."
            elif match["tool"] == "clearance":
                action = "Tester le point bloquant avec le gabarit et la posture du joueur, dans les deux sens."
            elif match["tool"] == "spawns":
                action = "Chronométrer chaque accès par profil. Vérifier le repli et le premier tir depuis le camp opposé."
            elif match["tool"] == "sightlines" and match["code"] in ("NO_CUE", "SHORT_CUE"):
                action = "Avancer le signal ou retarder l’exposition. Vérifier la marge depuis chaque accès."
            elif match["tool"] == "racing" and match["code"] == "SHORT":
                action = "Comparer le tour lancé aux temps visés et ajouter un secteur avec une décision de pilotage."
            elif match["tool"] == "economy" and match["code"] == "BLOCKED":
                action = "Recalculer le coût et les prérequis à la première action refusée."
            return f"{match['code']} — {action}"
    return f"{issues[0]['code']} — Reproduire le premier écart en jeu avant de modifier les règles."


def read(path):
    def invalid(value):
        raise ValueError(f"Nombre JSON invalide • {value}")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                          parse_constant=invalid)
    except (ValueError, OSError) as exc:
        raise ValueError(f"{path.name} • {exc}") from exc


def load(root, key):
    check(named(key) and not PureWindowsPath(key).anchor and ":" not in key,
          "Chemin relatif attendu")
    rel = Path(key)
    check(not rel.is_absolute() and ".." not in rel.parts and rel.suffix.lower() == ".json",
          f"Fichier JSON local attendu • {key}")
    target = (root / rel).resolve()
    check(root in target.parents and target.is_file(), f"Fichier absent ou hors du dossier • {key}")
    return read(target)


def compare(old, current, limit):
    rows, issues = {}, []
    for key in ROUTES:
        left, right = (r["routes"].get(key) for r in (old, current))
        if left is None or right is None:
            if left and key == "explore":
                issues.append(dict(code="LOST_ROUTE", detail="Parcours d’exploration absent ou invalide"))
            continue
        row = rows[key] = {m: right[m] - left[m] for m in ("distance", "active_s", "wait_s")}
        base = left["active_s"]
        if base > 0 and limit is not None and key != "explore":
            kept = right.get("repetition", {}).get("remaining_active_s", right["active_s"])
            reference = left.get("repetition", {}).get("remaining_active_s", base)
            lost = (reference - kept) / reference * 100 if reference > kept else 0
            if lost > limit + 1e-9:
                issues.append(dict(code="TIME_DROP", detail=f"{ROUTES[key]} • baisse de "
                                   f"{lost:.1f} % pour {limit:g} % admis"))
    a, b = ({issue["code"] for issue in r["issues"]} for r in (old, current))
    return dict(delta=rows, new_codes=sorted(b-a), resolved_codes=sorted(a-b),
                recurring_codes=sorted(a & b), issues=issues)


def reconcile(runs, log, issues):
    """Comparer deux exports de la même session, sans déduire le facultatif du trajet."""
    indexed = {r["id"]: r for r in runs}
    pairs = 0
    for trace in log["runs"]:
        run = indexed.get(trace["id"])
        if not run:
            continue
        pairs += 1
        mismatches = []
        if trace["completed"] != (run["outcome"] == "completed"):
            mismatches.append("issue de la partie")
        for field, measured in (("elapsed_s", run["elapsed_s"]), ("pause_s", run["nonplay_s"]),
                                ("progress_s", run["main_s"] + run["optional_s"]),
                                ("replay_s", run["replay_s"])):
            if trace[field] is not None and abs(trace[field] - measured) > 0.001:
                mismatches.append(field)
        if mismatches:
            issues.append(dict(tool="traces", code="RUN_MISMATCH",
                               detail=trace["id"] + " • " + ", ".join(mismatches)))
    return pairs


def link_case(link, inputs, reports, issues):
    """Recouper le même parcours en conception, en géométrie et dans la scène."""
    fields(link, "distance_tolerance anchors campaign_route", "", "Raccords")
    keys = {"extensions", "footprint", "scene", "campaign"}
    check(keys <= reports.keys(), "Le raccord demande extensions, footprint, scene et campaign")
    tolerance = number(link["distance_tolerance"], "distance_tolerance")
    anchors, route = link["anchors"], link["campaign_route"]
    check(isinstance(anchors, dict) and len(anchors) >= 2 and named(route), "Raccords incomplets")
    shape, live = reports["footprint"], reports["scene"]
    check(shape["unit"] == live["unit"] == reports["extensions"]["unit"] and
          len(shape["path"][0]) == inputs["scene"]["dimensions"], "Dimensions ou unités incompatibles")
    routes = {r["id"]: r["active_s"] for c in inputs["campaign"]["chapters"] for r in c["routes"]}
    check(route in routes, "Branche de campagne inconnue")
    proposed = reports["extensions"]["proposal"]
    base = proposed["plan"] if proposed else inputs["extensions"]["base"]
    ordered = []
    for key, index in anchors.items():
        check(key in inputs["scene"]["anchors"] and key in base["main"] and
              type(index) is int and 0 <= index < len(shape["path"]), f"Raccord inconnu • {key}")
        ordered.append((base["main"].index(key), index))
        match = live["matches"].get(key)
        if match and math.dist(match["actual"], shape["path"][index]) > match["tolerance"] + 1e-8:
            issues.append(dict(tool="scene", code="PATH_ANCHOR", detail=f"{key} • hors du sommet {index} du trajet"))
    indices = [index for _, index in sorted(ordered)]
    check(indices == sorted(set(indices)), "Respecter l’ordre des repères sur le trajet")
    if proposed:
        after = proposed["after"]
        if abs(after["distance"] - shape["distance"]) > tolerance + 1e-8:
            issues.append(dict(tool="footprint", code="PATH_LENGTH",
                               detail=f"Tracé de {shape['distance']:.2f} {shape['unit']} pour {after['distance']:g} prévus"))
        if routes[route] is None or abs(after["main_s"] - routes[route]) > .5:
            issues.append(dict(tool="campaign", code="CHAPTER_TIME",
                               detail=f"{route} • reprendre les {after['main_s']:g} s actives de la proposition"))


def check_sessions(log, rows, build, source, issues, tool):
    check(log["source"] == source and log["build"] == build, "Provenance ou version différente des sessions")
    recorded = {a["id"]: a for a in log["runs"]}
    submitted = {r["id"]: r for r in rows}
    for key in sorted(recorded.keys() | submitted.keys()):
        actual, expected = recorded.get(key), submitted.get(key)
        if not actual or not expected:
            detail = "identifiant absent de l’un des relevés"
        else:
            fields = [k for k in ("source", "outcome", "profile") if actual[k] != expected[k]]
            fields += [k for k in playtests.TIMES if abs(actual[k] - expected[k]) > .001 + 1e-9]
            detail = ", ".join(fields)
        if detail:
            issues.append(dict(tool=tool, code="SESSION_MISMATCH", detail=f"{key} • {detail}"))


def check_case(root, case, mode):
    fields(case, "id", " ".join(TOOLS) + " before runs traces min_discoveries max_drop_pct link", "Cas")
    check(any(k in case for k in TOOLS), "Au moins un contrôle requis")
    if set(case) & {"before", "runs", "traces", "min_discoveries"}:
        check("plan" in case, "Un plan courant est requis")
    if "max_drop_pct" in case:
        check("before" in case and number(case["max_drop_pct"], "max_drop_pct") <= 100,
              "max_drop_pct exige before et un pourcentage entre 0 et 100")
    minimum = case.get("min_discoveries", 0)
    check(type(minimum) is int and minimum >= 0, "min_discoveries doit être un entier positif ou nul")
    results, issues, notes = {}, [], []
    row = {"id": case["id"], "results": results, "issues": issues, "notes": notes}

    def include(key, report):
        results[key] = report
        for issue in report["issues"]:
            if isinstance(issue, str):
                issue = dict(code="PLAYTEST", detail=issue)
            issues.append(dict(tool=key, **issue))

    inputs = {}
    for key, run in TOOLS.items():
        if key not in case:
            continue
        data = load(root, case[key])
        inputs[key] = data
        if key=="routines" and "dressing" in results:
            include(key, routines.audit(data, results["dressing"]))
        elif key=="agentsim" and "blockout" in results:
            include(key, agentsim.simulate(results["blockout"],data))
        else:
            include(key, run(data))
        if key in ("agentsim","expedition","shortcuts") or (key=="engagement" and data["source"]=="synthetic"):
            notes.append("Durées modélisées. Vérifier la découverte et les raccourcis avec des joueurs en jeu.")
        if key == "framing":
            row["frames"] = data["frames"]
        if key == "sessions" and data["source"] == "synthetic":
            notes.append("Horaires simulés. Aucune durée de découverte humaine ne peut en être déduite.")
        if key == "scene" and results[key]["source"] == "synthetic":
            notes.append("Capture simulée. Contrôler les positions et les quantités après le chargement en jeu.")
        if key == "extensions":
            notes.append("La proposition est un plan de travail. Mesurer les choix et les deux vitesses dans la scène.")
        if key in ("pacing", "checkpoints") and "match_route" in data:
            check("plan" in case, "match_route exige un plan dans le même cas")
            ref = data["match_route"]
            route = results["plan"]["routes"].get(ref)
            report = results[key]
            active = report["active_s" if key == "pacing" else "duration_s"]
            if not route or abs(route["active_s"] - active) > 0.001 or (
                    key == "pacing" and abs(route["wait_s"] - report["passive_s"]) > 0.001):
                detail = f"{ROUTES[ref]} • relevé de {active:g} s actives"
                if key == "pacing":
                    detail += f" et {report['passive_s']:g} s passives"
                detail += (f" • plan de {route['active_s']:g} s actives et {route['wait_s']:g} s passives"
                           if route else " • route non disponible dans le plan")
                issues.append(dict(tool=key, code="ROUTE_MISMATCH", detail=detail))
        if key == "checkpoints" and results[key]["untested"]:
            notes.append("Reprises sans contrôle de l’état restauré • " + ", ".join(results[key]["untested"]))
        if key == "grid":
            row["geometry"] = {"rows": data["rows"], "body": data["body"]}
        if key == "scope" and "plan" in case:
            check(plan["unit"] == data["unit"] and
                  all(plan["targets"].get(k) == v for k, v in data["targets"].items()),
                  "Dimensions et plan doivent partager unité et objectifs de temps")
        if key == "plan":
            plan = data
            row["targets"] = plan["targets"]
            sensitivity = results["plan"]["sensitivity"]
            if sensitivity and sensitivity["margin_s"] >= 0 and (
                    sensitivity["half_action_time_s"] < plan["targets"]["main_min_s"]):
                notes.append("Des actions deux fois plus rapides font passer la découverte sous "
                             "la cible. Chronométrer les interactions les plus longues.")
    if "sessions" in results and "benchmarks" in results:
        candidate = inputs["benchmarks"]["candidate"]
        check_sessions(results["sessions"], candidate["runs"], candidate["build"],
                       inputs["benchmarks"]["provenance"], issues, "benchmarks")
    if "link" in case:
        link_case(case["link"], inputs, results, issues)
    if "before" in case:
        old = load(root, case["before"])
        row["before"] = audit.audit(old)
        check(old["unit"] == plan["unit"] and old["targets"] == plan["targets"],
              "Comparer à unité et cibles identiques")
        include("comparison", compare(row["before"], results["plan"], case.get("max_drop_pct")))
    discoveries = 0
    if "runs" in case or ("sessions" in results and "plan" in case):
        if "runs" in case:
            meta = case["runs"]
            fields(meta, "file build source", "", "Parties")
            check(named(meta["build"]) and meta["source"] in ("game", "synthetic"),
                  "Version et provenance des parties requises")
            runs = load(root, meta["file"])
        else:
            meta = results["sessions"]
            runs = meta["runs"]
        report = playtests.analyze(plan, runs)
        if "sessions" in results and "runs" in case:
            check_sessions(results["sessions"], runs, meta["build"], meta["source"], issues, "sessions")
        report.update(build=meta["build"], source=meta["source"])
        include("runs", report)
        if mode == "project" and meta["source"] == "game" and not any(
                item["code"] == "SESSION_MISMATCH" for item in issues):
            discoveries = report["new_player_discoveries"]
        abandoned = sum(s["abandoned"] for s in report["groups"])
        if abandoned:
            notes.append(f"Abandons à examiner séparément des durées des réussites — {abandoned}.")
    if "traces" in case:
        log = traces.analyze(plan, load(root, case["traces"]))
        include("traces", log)
        if "runs" in results:
            check(log["build"] == meta["build"] and log["source"] == meta["source"],
                  "Versions ou provenances différentes pour parties et traces")
            row["matched_runs"] = reconcile(runs, log, issues)
            if not row["matched_runs"]:
                notes.append("Parties et traces sans identifiant commun. Aucun temps recoupé.")
    if "plan" in case:
        row["discoveries"] = discoveries
        if not discoveries:
            notes.append("Aucun essai en jeu ne documente une première partie terminée par un nouveau joueur.")
        if minimum > discoveries:
            issues.append(dict(tool="runs", code="SAMPLE", detail=f"{discoveries} découverte(s) "
                               f"terminée(s) en jeu sur {minimum} demandée(s)"))
    row["status"] = "review" if issues else "within_model"
    row["first_check"] = first_check(issues)
    return row


def review(path):
    path = Path(path).resolve()
    spec = read(path)
    fields(spec, "name mode cases", "", "Revue")
    check(named(spec["name"]) and spec["mode"] in ("example", "project"), "Nom ou mode invalide")
    check(isinstance(spec["cases"], list) and spec["cases"], "Liste de cas vide ou invalide")
    seen, cases = set(), []
    for case in spec["cases"]:
        check(isinstance(case, dict) and named(case.get("id")), "Identifiant de cas requis")
        key = case["id"].strip().casefold()
        check(key not in seen, f"Cas en double • {case['id']}")
        seen.add(key)
        try:
            cases.append(check_case(path.parent, case, spec["mode"]))
        except ValueError as exc:
            raise ValueError(f"{case['id']} • {exc}") from exc
    amount = sum(len(c["issues"]) for c in cases)
    return dict(name=spec["name"], mode=spec["mode"], cases=cases, issues_count=amount,
                status="review" if amount else "within_model")


def describe(issue):
    parts = [LABELS[issue["tool"]], issue["code"]]
    parts.extend(str(issue[k]) for k in ("zone", "step", "action", "run") if k in issue)
    detail = issue["detail"]
    parts.append(", ".join(detail) if isinstance(detail, list) else detail)
    return " • ".join(parts)


def render(result):
    tag = "Exemples fictifs" if result["mode"] == "example" else "Projet"
    lines = [f"{tag} — {result['name']} — {result['issues_count']} écart(s)"]
    for row in result["cases"]:
        lines.append(f"\n{row['id']} — " + ", ".join(LABELS[k] for k in row["results"]))
        if row["first_check"]:
            lines.append("  En priorité • " + row["first_check"])
        sizing = row["results"].get("scope")
        if sizing and not sizing["issues"]:
            lines.append(f"  Longueur • {sizing['minimum']['distance']:g} à "
                         f"{sizing['maximum']['distance']:g} {sizing['unit']}")
        for key, route in row["results"].get("plan", {}).get("routes", {}).items():
            old = row.get("before", {}).get("routes", {}).get(key)
            before = f"{old['active_s']:g} → " if old else ""
            lines.append(f"  {ROUTES[key]} • {before}{route['active_s']:g} s actives")
        if "world" in row["results"]:
            lines.append(f"  Axes desservis • {row['results']['world']['coverage_pct']:.2f} %")
        for key, g in row["results"].get("coverage", {}).get("groups", {}).items():
            lines.append(f"  {key} • {g['coverage_pct']:.2f} % du sol en {g['within_s']:g} s")
        for key, post in row["results"].get("sightlines", {}).get("posts", {}).items():
            lines.append(f"  {key} • points lisibles {len(post['readable'])}, utilisables {len(post['usable'])}")
        for key, item in row["results"].get("supplies", {}).get("routes", {}).get("poor", {}).get("resources", {}).items():
            for place in item["placements"]:
                lines.append(f"  {key} • variante pauvre • +{place['count']} avant {place['stage']}")
        for key, data in row["results"].items():
            if key in PRODUCTION:
                lines.extend("  " + s for s in PRODUCTION[key].render(data).splitlines())
            elif key in ("pacing", "checkpoints", "seeds", "openings"):
                show = {"pacing": pacing, "checkpoints": checkpoints, "seeds": seeds, "openings": openings}[key]
                lines.extend("  " + s for s in show.render(data).splitlines())
            elif key == "jumps":
                for name, jump in data["jumps"].items():
                    lines.append(f"  {name} • impulsion sur {jump['window_ms']:.1f} ms")
            elif key == "clearance":
                for name, trip in data["trips"].items():
                    status = f"{len(trip['changes'])} changement(s) de posture" if trip["passable"] else trip["blocked_at"]
                    lines.append(f"  {name} • {status}")
            elif key == "staging":
                lines.append(f"  {len(data['items'] or {})} placements • {len(data['excluded'])} options écartées")
            elif key == "spawns":
                for name, goal in data["goals"].items():
                    gap = "non mesuré" if goal["gap_s"] is None else f"{goal['gap_s']:g} s"
                    lines.append(f"  {name} • écart {gap}")
            elif key == "extraction":
                lines.append(f"  Places attribuées • {data['assigned']} pour {data['required']} requises")
            elif key == "logistics":
                lines.append(f"  Livraisons à temps • {data['by_due']} sur {data['goal']['amount']} demandées")
        lines.extend("  ! " + describe(item) for item in row["issues"])
        lines.extend("  · " + item for item in row["notes"])
    lines.append("\nCes contrôles portent sur les données fournies. Confirmer le résultat dans le jeu.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--json", action="store_true", help="Inclure les rapports détaillés")
    parser.add_argument("--html", type=Path, help="Créer un nouveau rapport HTML hors ligne")
    args = parser.parse_args()
    try:
        result = review(args.manifest)
        output = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) if args.json else render(result)
        if args.html:
            from review_html import page
            check(args.html.suffix.lower() == ".html", "Le rapport doit porter l’extension .html")
            content = page(result, LABELS, ROUTES, describe)
            with args.html.open("x", encoding="utf-8") as file:
                file.write(content)
        print(output)
        return int(bool(result["issues_count"]))
    except (ValueError, OSError, ArithmeticError, RuntimeError) as exc:
        print(f"Erreur de revue • {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
