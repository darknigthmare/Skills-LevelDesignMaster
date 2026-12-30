"""Comparer des transitions horodatées au graphe du niveau. Voir references/traces.md."""
import argparse
import json
import math
import sys
from pathlib import Path

from audit import check, durations, fields, named, number, search, unique, validate

TYPES = {"node": "node", "save": "slot", "reload": "slot node milestones",
         "pause": "", "resume": ""}
EPSILON = 0.001  # résolution en secondes


def events_for(run, end):
    events = run["events"]
    check(isinstance(events, list) and events, f"{run['id']} • événements manquants")
    last, paused = 0, False
    for i, event in enumerate(events):
        label = f"{run['id']} • events[{i}]"
        kind = event.get("type") if isinstance(event, dict) else None
        check(named(kind) and kind in TYPES, f"{label} • type inconnu")
        fields(event, "at_s type " + TYPES[kind], "", label)
        now = number(event["at_s"], label)
        check(now >= last, f"{label} • temps décroissant")
        check(i or (kind == "node" and now == 0), f"{label} • commencer sur un lieu à 0 s")
        check(paused == (kind == "resume"), f"{label} • alternance pause/resume invalide")
        paused = kind == "pause"
        for key in ("node", "slot"):
            check(key not in event or named(event[key]), f"{label} • {key} vide")
        if kind == "reload":
            marks = event["milestones"]
            check(isinstance(marks, list) and all(named(n) for n in marks)
                  and len(set(marks)) == len(marks), f"{label} • liste de jalons invalide")
        if event.get("node") == end:
            check(i == len(events) - 1, f"{label} • événements après la sortie")
        yield event, now - last
        last = now


def replay(plan, run, edges, objectives, tracked, fastest, issues):
    before = len(issues)
    slots, reached = {}, set()
    segments, links, reloads = [], [], []
    current = tail = None
    active = paused = progress = pending = 0

    def report(code, detail):
        issues.append({"code": code, "detail": f"{run['id']} • {now:g} s • {detail}"})

    for event, delta in events_for(run, plan["exit"]):
        now, kind = event["at_s"], event["type"]
        if kind == "resume":
            paused += delta
            continue
        active += delta
        pending += delta
        if progress is not None:
            progress += delta
        if kind == "pause":
            continue
        if kind == "save":
            slots[event["slot"]] = (current, reached.copy(), progress, pending, tail)
            continue

        node = event["node"]
        if node not in plan["nodes"]:
            report("UNKNOWN_NODE", f"Lieu absent du plan • {node}")
        if kind == "reload":
            slot, restored = event["slot"], set(event["milestones"])
            checkpoint = slots.get(slot)
            valid = False
            if checkpoint is None:
                report("UNKNOWN_SAVE", f"Aucune sauvegarde enregistrée pour {slot}")
            else:
                origin, marks, progress, pending, tail = checkpoint
                valid = node == origin and marks == restored
                if not valid:
                    report("RESTORE", f"{slot} • attendu {origin} {sorted(marks)}, "
                                      f"observé {node} {sorted(restored)}")
            if not valid:
                # Continuer depuis le relevé, sans inventer la durée d’une branche inconnue.
                progress, pending, tail = None, 0, None
            current, reached = node, restored & tracked
            reloads.append(dict(at_s=now, slot=slot, node=node, milestones=sorted(restored),
                                matches_save=valid))
            continue

        if current is None:
            if node != plan["start"]:
                report("BAD_START", f"Départ en {node} au lieu de {plan['start']}")
        else:
            edge = edges.get((current, node))
            label = f"{current} → {node}"
            fast = None
            if edge is None:
                report("UNKNOWN_EDGE", f"Liaison absente du plan • {label}")
            else:
                missing = set(edge.get("needs", ())) - reached
                if missing:
                    report("MISSING_NEEDS", f"{label} • prérequis absents {sorted(missing)}")
                fast = sum(durations(plan, edge, True))
                if pending + EPSILON < fast:
                    report("FAST_EDGE", f"{label} • {pending:.3f} s actives, "
                                        f"estimation rapide {fast:.3f} s")
            segments.append({"from": current, "to": node, "at_s": now, "active_s": pending,
                             "rush_s": fast})
            # Une chaîne d’indices garde les embranchements sans recopier tout le chemin.
            links.append(tail)
            tail = len(segments) - 1
        pending, current = 0, node
        if node in tracked:
            reached.add(node)

    check(math.isfinite(active + paused) and (progress is None or math.isfinite(progress)),
          f"{run['id']} • total hors limites")
    for segment in segments:
        segment["retained"] = False if progress is not None else None
    while progress is not None and tail is not None:
        segments[tail]["retained"] = True
        tail = links[tail]
    completed = current == plan["exit"] and kind == "node"
    missing = sorted(objectives - reached)
    if not completed:
        report("UNFINISHED", f"Dernier lieu observé • {current}. Sortie non confirmée.")
    else:
        if missing:
            report("MISSED_OBJECTIVE", f"Sortie sans les objectifs {missing}")
        if fastest is None:
            report("NO_MODEL_EXIT", "Sortie observée alors que le plan ne permet aucune fin")
        elif progress is not None and progress + EPSILON < fastest:
            report("FAST_RUN", f"{progress:.3f} s conservées, minimum modélisé {fastest:.3f} s")
        if progress is not None and progress + EPSILON < plan["targets"]["rush_min_s"]:
            report("RUSH", f"{progress:.3f} s conservées, cible {plan['targets']['rush_min_s']:g} s")
    return dict(id=run["id"], completed=completed, verified=completed and before == len(issues),
                elapsed_s=now, active_s=active, pause_s=paused, progress_s=progress,
                replay_s=None if progress is None else max(0, active - progress),
                missing_objectives=missing, segments=segments, reloads=reloads)


def analyze(plan, traces):
    edges = validate(plan)
    fields(traces, "plan build source runs", "", "Traces")
    check(traces["plan"] == plan["name"], "Traces et plan de noms différents")
    check(named(traces["build"]), "Version du jeu requise")
    check(traces["source"] in ("game", "synthetic"), "source doit valoir game ou synthetic")
    check(isinstance(traces["runs"], list) and traces["runs"], "Au moins une trace requise")
    objectives = {k for k, node in plan["nodes"].items() if node.get("objective")}
    tracked = objectives | {n for edge in edges.values() for n in edge.get("needs", [])}
    # L’audit du plan reste séparé. On emprunte seulement sa route la plus rapide.
    route = search(plan, edges, objectives, lambda code, detail: None)
    fastest = None if not route else sum(sum(durations(plan, edges[a, b], True))
                                       for a, b in zip(route, route[1:]))
    ids, runs, issues = set(), [], []
    for i, run in enumerate(traces["runs"]):
        fields(run, "id events", "", f"runs[{i}]")
        check(named(run["id"]) and run["id"] not in ids, f"runs[{i}] • id vide ou répété")
        ids.add(run["id"])
        runs.append(replay(plan, run, edges, objectives, tracked, fastest, issues))
    return dict(name=plan["name"], build=traces["build"], source=traces["source"],
                status="review" if issues else "within_model", issues=issues, runs=runs,
                rush_s=fastest, completed=sum(r["completed"] for r in runs),
                verified=sum(r["verified"] for r in runs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("traces", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = analyze(*(json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
                           for p in (args.plan, args.traces)))
    except (OSError, ValueError, RecursionError, OverflowError) as err:
        print(f"Entrée invalide • {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        print(f"{result['name']} • {result['build']} • {result['source']}")
        for run in result["runs"]:
            status = "conforme au modèle" if run["verified"] else "à examiner"
            retained = "inconnue" if run["progress_s"] is None else f"{run['progress_s']:g} s"
            print(f"{run['id']} • {status} • {run['active_s']:g} s actives • "
                  f"{run['pause_s']:g} s hors jeu • progression {retained}")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
