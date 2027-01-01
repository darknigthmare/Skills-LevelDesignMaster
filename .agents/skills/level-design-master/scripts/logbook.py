"""Comparer le journal de navigation à la mission et isoler les secondes manquantes."""

import argparse
from collections import defaultdict
import json
from math import ceil, cos, pi
from pathlib import Path
from statistics import median
import sys

from audit import check, fields, named
from design_cli import finish, integer
from playtests import PROFILES, SOURCES
import review
import voyage


def options(course, fmt, done, earned):
    """Même fenêtre de choix que Sea.options, avant la prochaine escale obligatoire."""
    if done == len(fmt["ids"]):
        return set()
    key = fmt["ids"][done]
    choices = {(key, "main")}
    if "escape" in course["water"][key]:
        choices.add((key, "escape"))
    for reward in fmt["rewards"]:
        if reward["id"] in earned:
            if reward["target"] == key:
                choices.add((key, "unlock"))
        elif done and reward["at"] == fmt["ids"][done-1]:
            choices.add((reward["at"], "side:"+reward["id"]))
    return choices


def winch_ms(seed, pressure):
    """Horloge déterministe du treuil automatique, cadence de Sea.solve à 60 Hz."""
    n = seed + pressure*293
    clock = 0
    for start, width in ((.24,.1), (.69,.08), (.41,.14))[:3 if pressure >= 4 else 2]:
        n = (n*1664525 + 1013904223) % 2**32
        center = start + n/2**32*width
        for _ in range(180):
            clock += 1/60
            cursor = .5 - .5*cos(clock*(.48+pressure*.065)*2*pi)
            if abs(cursor-center) <= .16-.012*pressure:
                break
        else:
            raise ValueError("Treuil automatique hors modèle")
    return round(clock*1000)


def verify(course, row, bot, direct, label, initial_hull):
    key, variant = row["id"], row["variant"]
    track = course["water"][key][variant]
    station = course["stations"][key]
    game = "treuil" if variant.startswith("side:") else station["game"]
    need = (3 if track["pressure"] >= 4 else 2) if game == "treuil" else 1
    for k in ("contacts","resets","impacts","hints","other_ms"):
        integer(row[k], label+" "+k)
    integer(row["turns"], label+" turns", need)
    integer(row["hull"], label+" hull", 1, 4)
    integer(row["move_ms"], label+" move_ms", 1)
    integer(row["work_ms"], label+" work_ms", 0 if bot else 1)
    goals = sum(r["kind"] == "goal" for r in track["rows"])
    check(row["contacts"] == goals, f"{label} • {goals} passages obligatoires attendus")
    hazards = sum(r["kind"] in ("gate", "wreck") for r in track["rows"])
    aid = sum(r["kind"] == "aid" for r in track["rows"])
    # La coque persiste. Un remorquage ajoute trois points et compte comme une reprise.
    hits = row["impacts"]
    gain = row["hull"] - initial_hull + hits
    fewest = max(0, hits-hazards, ceil((gain-aid)/3))
    most = min(row["resets"], max(0, (hits-initial_hull)//3+1), gain//3)
    check(fewest <= most and (hazards or not hits), label+" • coque ou chocs incompatibles")
    # Une reprise remonte de 13 m au plus sur cible ou d'un intervalle entier au remorquage.
    distance, resets = track["length"], row["resets"]
    interval = distance/(len(track["rows"])-1)
    def travelled(tows):
        return distance + min(13, interval)*(resets-tows) + interval*tows
    low = travelled(fewest)/course["fast"]
    high = travelled(most)/course["speed"]
    move = row["move_ms"]
    check(low*1000-1 <= move <= high*1000+1, label+" • durée de pilotage impossible")
    # Un ancien journal sans mesure de reprise ne peut créditer la durée supplémentaire.
    # Exclure alors la borne haute compatible avec la vitesse et les remorquages possibles.
    lower = max(0,(travelled(fewest)-distance)*1000/course["fast"], move-distance*1000/course["speed"])
    upper = min((travelled(most)-distance)*1000/course["speed"],move-distance*1000/course["fast"])
    replay = integer(row.get("replay_ms",max(0,round(upper))),label+" replay_ms")
    check(lower-1 <= replay <= upper+1 and (resets or not replay), label+" • durée de reprise impossible")
    if bot:
        expected = distance*1000/course["fast" if direct else "speed"]
        check(abs(move-expected) <= 1 and not (row["impacts"] or resets or row["other_ms"]
              or row["hints"]) and row["hull"] == 4, label+" • pilotage automatique incohérent")
        work = winch_ms(station["seed"], track["pressure"]) if game == "treuil" else 0
        check(row["work_ms"] == work and (game != "treuil" or row["turns"] == need),
              label+" • horloge automatique incohérente")
    return replay


def measure(course, fmt, attempt):
    ident, log = attempt["id"], attempt["log"]
    direct = attempt["profile"] == "direct"
    bot = attempt["source"] == "bot"
    check(not bot or attempt["profile"] in ("direct","discovery"), ident+" • profil automatique inconnu")
    check(isinstance(log,list) and len(log) <= len(fmt["ids"])+len(fmt["rewards"]),
          ident+" • longueur de journal invalide")
    schedule = fmt["schedule"] if direct else [[k,"main"] for k in fmt["ids"]]
    earned, spans, sectors = set(), [], []
    done = main = optional = other = replayed = 0
    for index, row in enumerate(log):
        fields(row, "id variant move_ms work_ms other_ms turns contacts impacts resets hints hull",
               "replay_ms", f"{ident} • étape {index+1}")
        key, variant = row["id"], row["variant"]
        check(named(key) and named(variant), ident+" • escale et variante attendues")
        label = f"{ident} • étape {index+1} • {key}/{variant}"
        check((key,variant) in options(course,fmt,done,earned), label+" • accès ou ordre impossible")
        if bot:
            check(index < len(schedule) and [key,variant] == schedule[index],
                  label+" • parcours automatique incohérent")
        replay = verify(course, row, bot, direct, label, log[index-1]["hull"] if index else 4)
        side = variant.startswith("side:")
        move, work = row["move_ms"]-replay, row["work_ms"]
        track = course["water"][key][variant]
        base = course["water"][key]["main"]
        zone = course["stages"][key]["zone"]
        if side:
            earned.add(variant[5:])
            optional += move+work
        else:
            done += 1
            main += move+work
        plan_move = ceil(track["length"]/course["fast" if direct else "speed"])*1000
        seconds = track["planned_s"]
        plan_work = (max(1,seconds//2) if direct and seconds else seconds)*1000
        baseline = (ceil(base["length"]/course["speed"])+base["planned_s"])*1000
        sectors.append(dict(id=key,variant=variant,zone=zone,move_ms=move,work_ms=work,replay_ms=replay,
                            replay_estimated=bool(row["resets"] and "replay_ms" not in row),
                            planned_ms=plan_move+plan_work,active_ms=move+work,
                            move_gap_ms=plan_move-move,work_gap_ms=plan_work-work,
                            gap_ms=plan_move+plan_work-move-work,
                            main_gap_ms=None if side else baseline-move-work))
        # Une validation par escale. Le détail des entrées n'est pas horodaté.
        elapsed = main+optional+other+replayed
        spans.append(dict(zone=zone, mode="optional" if side else "main", until_ms=elapsed,
                          action=dict(verb="valider", target=key+"/"+variant, effect=track["description"])))
        if replay:
            replayed += replay
            spans.append(dict(zone=zone,mode="replay",until_ms=elapsed+replay))
        other += row["other_ms"]
        if row["other_ms"]:
            spans.append(dict(zone=zone,mode="wait",until_ms=main+optional+other+replayed))
    integer(main+optional+other+replayed, ident+" • durée totale")
    completed = attempt["outcome"] == "completed"
    check(completed == (done == len(fmt["ids"])), ident+" • résultat incompatible avec les étapes")
    meta = {k: attempt[k] for k in ("id","profile","source","outcome")}
    fast_gap = max(0, fmt["min_fast_s"]*1000-main-optional) if completed else None
    main_gap = max(0, fmt["min_main_s"]*1000-main) if completed and attempt["profile"] == "discovery" else None
    summary = dict(meta, minutes=fmt["minutes"], main_ms=main, optional_ms=optional, other_ms=other,
                   active_ms=main+optional, elapsed_ms=main+optional+other+replayed, sectors=sectors,replay_ms=replayed,
                   fast_deficit_ms=fast_gap, main_deficit_ms=main_gap)
    return summary, dict(meta, spans=spans)


def audit(course, report):
    fields(report, "name build version attempts", "", "Journal")
    for k in ("name","build","version"):
        check(report[k] == course[k], "Journal d’un autre parcours • "+k)
    attempts = report["attempts"]
    check(isinstance(attempts,list) and 1 <= len(attempts) <= 5000, "De 1 à 5 000 parties")
    formats = {f["minutes"]:f for f in course["formats"]}
    rows, issues, groups, exports = [], [], [], []
    by_group, packets = defaultdict(list), defaultdict(list)
    seen, lines = set(), 0
    for a in attempts:
        fields(a, "id minutes profile source outcome log", "", "Partie")
        ident = a["id"]
        check(named(ident) and ident not in seen, "Identifiant de partie vide ou répété")
        seen.add(ident)
        minutes = integer(a["minutes"], "minutes", 1, 1440)
        check(minutes in formats and a["source"] in tuple(SOURCES) and a["profile"] in tuple(PROFILES)
              and a["outcome"] in ("completed","abandoned"), ident+" • format, profil, origine ou résultat inconnu")
        row, packet = measure(course,formats[minutes],a)
        lines += len(a["log"])
        check(lines <= 50000, "Découper le journal par format ou provenance")
        rows.append(row)
        key = minutes, a["profile"], a["source"]
        by_group[key].append(row)
        if packet["spans"]:
            packets[key].append(packet)
        for field, code, label in (("fast_deficit_ms","LOG_FAST_SHORT","plancher rapide"),
                                   ("main_deficit_ms","LOG_MAIN_SHORT","découverte principale")):
            if row[field]:
                issues.append(dict(code=code, detail=f"{ident} • {label} • manque {row[field]/1000:g} s"))
    for key, items in by_group.items():
        minutes, profile, source = key
        fmt = formats[minutes]
        wins = [a for a in items if a["outcome"] == "completed"]
        groups.append(dict(minutes=minutes,profile=profile,source=source,completed=len(wins),
                           abandoned=len(items)-len(wins),planned_ms=fmt["active_s"]*1000,
                           planned_fast_ms=fmt["fast_s"]*1000,min_fast_ms=fmt["min_fast_s"]*1000,
                           min_main_ms=fmt["min_main_s"]*1000,
                           median_main_ms=median(a["main_ms"] for a in wins) if wins else None,
                           shortest_active_ms=min((a["active_ms"] for a in wins),default=None)))
        if packets[key]:
            targets = dict(min_main_ms=fmt["min_main_s"]*1000 if profile == "discovery" else 0,
                           min_targets=0,max_same=50000,max_gap_ms=10**9)
            exports.append(dict(name=f"{course['name']} • {minutes} min • {profile} • {source}",
                                build=course["build"], source="synthetic" if source == "bot" else "game",
                                targets=targets,attempts=packets[key]))
    for minutes in sorted({a["minutes"] for a in rows}):
        if not any(a["minutes"] == minutes and a["outcome"] == "completed" for a in rows):
            issues.append(dict(code="LOG_UNFINISHED",detail=f"{minutes} min • aucune arrivée"))
    newcomers = sum(a["source"] == "new_player" and a["profile"] == "discovery" and
                    a["outcome"] == "completed" for a in rows)
    return finish(course["name"], issues, build=course["build"], version=course["version"],
                  attempts=rows, groups=groups, new_player_discoveries=newcomers, sessions=exports)


def render(r):
    lines = [f"Découvertes terminées déclarées par de nouveaux joueurs • {r['new_player_discoveries']}"]
    if any(a["source"] == "bot" for a in r["attempts"]):
        lines.append("Les robots mesurent des parcours automatiques. Aucune durée humaine n’en est déduite.")
    for g in r["groups"]:
        if g["completed"]:
            lines.append(f"{g['minutes']} min • {SOURCES[g['source']]} • {PROFILES[g['profile']]} • "
                         f"médiane principale {g['median_main_ms']/1000:g} s sur {g['planned_ms']/1000:g} s prévues "
                         f"• meilleur temps actif {g['shortest_active_ms']/1000:g} s "
                         f"pour un plancher de {g['min_fast_ms']/1000:g} s")
    for row in r["attempts"]:
        lines.append(f"{row['id']} • {row['minutes']} min • {SOURCES[row['source']]} • "
                     f"{PROFILES[row['profile']]} • {row['outcome']} • {row['main_ms']/1000:g} s principales, "
                     f"{row['optional_ms']/1000:g} s annexes, {row['replay_ms']/1000:g} s de reprises "
                     f"et {row['other_ms']/1000:g} s hors jeu")
        for s in row["sectors"]:
            if s["gap_ms"] > 0 or (row["profile"] == "discovery" and (s["main_gap_ms"] or 0) > 0):
                base = ""
                if row["profile"] == "discovery" and s["variant"] in ("escape","unlock"):
                    base = f" • écart à la voie principale {s['main_gap_ms']/1000:+g} s"
                lines.append(f"  {s['zone']} • {s['id']}/{s['variant']} • {s['active_ms']/1000:g} s "
                             f"sur {s['planned_ms']/1000:g} s prévues • écarts prévus moins observés "
                             f"en pilotage {s['move_gap_ms']/1000:+g} s et intervention {s['work_gap_ms']/1000:+g} s{base}")
    return "\n".join(lines+[f"[{i['code']}] {i['detail']}" for i in r["issues"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("log",type=Path)
    parser.add_argument("--json",action="store_true")
    parser.add_argument("--sessions-dir",type=Path,help="Créer un dossier de lots pour sessions.py")
    args = parser.parse_args()
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        model = voyage.assemble(args.manifest)
        check(not model["issues"], "Parcours invalide • "+str(model["issues"]))
        r = audit(model["course"],review.read(args.log))
        if args.sessions_dir:
            args.sessions_dir.mkdir()
            for i, batch in enumerate(r["sessions"],1):
                with (args.sessions_dir/f"sessions-{i:03}.json").open("x", encoding="utf-8") as out:
                    json.dump(batch,out,indent=2,ensure_ascii=False,allow_nan=False)
        print(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False) if args.json else render(r))
        return int(bool(r["issues"]))
    except (OSError,ValueError,ArithmeticError,RecursionError) as exc:
        print(f"Journal invalide • {exc}",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
