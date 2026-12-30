"""Vérifier la pression des vagues et chercher une suite de réponses. Python 3.9+."""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from audit import check, fields, named, unique


def integer(x, label, minimum=0):
    check(type(x) is int and x >= minimum, f"{label} requiert un entier ≥ {minimum}")
    return x


def validate(plan):
    fields(plan, "name reaction_ms energy max_pressure waves answers attacks", "min_rest_ms", "Rencontre")
    check(named(plan["name"]), "Nom de rencontre requis")
    for key in ("reaction_ms", "energy", "max_pressure", "min_rest_ms"):
        integer(plan.get(key, 0), key)
    for key in ("waves", "answers", "attacks"):
        check(isinstance(plan[key], dict) and all(map(named, plan[key])), f"Table invalide • {key}")
    check(plan["waves"], "Déclarer au moins une vague")
    for name, w in plan["waves"].items():
        fields(w, "start_ms end_ms count weight", "survivors until_ms", name)
        for k in w:
            integer(w[k], name + "." + k, 1 if k in ("count", "weight", "survivors") else 0)
        check(w["end_ms"] > w["start_ms"], f"Vague vide ou inversée • {name}")
        if "survivors" in w or "until_ms" in w:
            check("survivors" in w and w["survivors"] <= w["count"] and
                  w.get("until_ms", 0) > w["end_ms"], f"Relève incohérente • {name}")
    for name, a in plan["answers"].items():
        fields(a, "startup_ms recovery_ms cost", "blocked", name)
        for k in ("startup_ms", "recovery_ms", "cost"):
            integer(a[k], name + "." + k)
        blocked = a.get("blocked", [])
        check(isinstance(blocked, list), f"Liste de blocages attendue • {name}")
        for span in blocked:
            check(isinstance(span, list) and len(span) == 2 and
                  integer(span[0], name) < integer(span[1], name), f"Blocage invalide • {name}")
    for name, a in plan["attacks"].items():
        fields(a, "wave cue_ms impact_ms answers", "", name)
        check(named(a["wave"]) and a["wave"] in plan["waves"], f"Vague inconnue • {name}")
        w = plan["waves"][a["wave"]]
        hit = integer(a["impact_ms"], name)
        check(w["start_ms"] <= hit < w.get("until_ms", w["end_ms"]),
              f"Impact hors présence • {name}")
        if a["cue_ms"] is not None:
            integer(a["cue_ms"], name)
        choices = a["answers"]
        check(isinstance(choices, list) and all(named(k) and k in plan["answers"] for k in choices)
              and len(choices) == len(set(choices)), f"Réponses invalides • {name}")


def measure_waves(plan, report):
    changes = defaultdict(list)
    for name, w in plan["waves"].items():
        changes[w["start_ms"]].append((name, w["count"]))
        changes[w["end_ms"]].append((name, w.get("survivors", 0)))
        if "until_ms" in w:
            changes[w["until_ms"]].append((name, 0))
    times = sorted(changes)
    windows, active = [], {}
    for start, end in zip(times, times[1:]):
        new = [key for key, n in changes[start] if plan["waves"][key]["start_ms"] == start]
        for key, count in changes[start]:
            if count:
                active[key] = count
            else:
                active.pop(key, None)
        if new and windows and plan.get("min_rest_ms", 0):
            previous = windows[-1]
            rest = 0 if previous["active"] else start - previous["start_ms"]
            if rest < plan["min_rest_ms"]:
                report("REST", f"{', '.join(new)} à {start} ms • répit de {rest} ms")
        pressure = sum(plan["waves"][key]["weight"] * n for key, n in active.items())
        windows.append(dict(start_ms=start, end_ms=end, active=dict(active), pressure=pressure))
        if pressure > plan["max_pressure"]:
            report("PRESSURE", f"{start}–{end} ms • {pressure} sur {plan['max_pressure']} • "
                   + ", ".join(f"{key} × {n}" for key, n in active.items()))
    return windows


def choices_for_hit(plan, name, attack, report):
    cue, hit = attack["cue_ms"], attack["impact_ms"]
    if cue is None:
        report("NO_CUE", f"{name} • aucun signal déclaré pour l’impact à {hit} ms")
        return set()
    if not attack["answers"]:
        report("NO_ANSWER", f"{name} • aucune parade ou échappatoire prévue")
        return set()
    timely, free = set(), set()
    for key in attack["answers"]:
        action = plan["answers"][key]
        start = hit - action["startup_ms"]
        if start < cue + plan["reaction_ms"]:
            continue
        timely.add(key)
        if not any(left <= hit and start < right for left, right in action.get("blocked", [])):
            free.add(key)
    if not timely:
        required = min(plan["answers"][k]["startup_ms"] for k in attack["answers"])
        missing = cue + plan["reaction_ms"] + required - hit
        report("SHORT_CUE", f"{name} • il manque {missing} ms pour la réponse la plus rapide")
    elif not free:
        report("BLOCKED", f"{name} • toutes les réponses à temps sont bloquées à l’approche de {hit} ms")
    return free


def solve(plan, report):
    groups = defaultdict(list)
    for name, attack in plan["attacks"].items():
        choices = choices_for_hit(plan, name, attack, report)
        groups[attack["impact_ms"]].append((name, choices))

    common = {}
    for hit, group in sorted(groups.items()):
        common[hit] = set.intersection(*(choices for name, choices in group))
        if not common[hit] and all(choices for name, choices in group):
            report("CONFLICT", f"{hit} ms • aucune réponse commune à "
                   + ", ".join(name for name, choices in group))
    if not all(common.values()):
        return None

    # À disponibilité identique, la réponse laissant le plus d'énergie domine.
    # Chaque état mémorise une seule chaîne de décisions pour produire un témoin.
    states = {0: (plan["energy"], None)}
    for hit, choices in common.items():
        following = {}
        margin = None
        for key in sorted(choices):
            action = plan["answers"][key]
            start = hit - action["startup_ms"]
            ready = hit + action["recovery_ms"]
            for previous, (energy, history) in states.items():
                if previous > start:
                    continue
                left = energy - action["cost"]
                margin = left if margin is None else max(left, margin)
                if left > following.get(ready, (-1, None))[0]:
                    step = dict(impact_ms=hit, answer=key, start_ms=start, energy_left=left)
                    following[ready] = (left, (step, history))
        if not following:
            if margin is None:
                report("RECOVERY", f"{hit} ms • aucune action disponible à temps après l’impact précédent")
            else:
                report("ENERGY", f"{hit} ms • il manque au moins {-margin} unité(s) d’énergie")
            return None
        states = following

    _, history = max(states.values(), key=lambda pair: pair[0])
    path = []
    while history:
        step, history = history
        path.append(step)
    return list(reversed(path))


def audit(plan):
    validate(plan)
    issues = []

    def report(code, detail):
        issues.append(dict(code=code, detail=detail))

    windows = measure_waves(plan, report)
    schedule = solve(plan, report)
    return dict(name=plan["name"], status="review" if issues else "within_model", issues=issues,
                windows=windows, peak_pressure=max(w["pressure"] for w in windows), schedule=schedule)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(plan)
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        print(f"Plan invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['name']} • {result['status']} • pic de pression {result['peak_pressure']}")
        for issue in result["issues"]:
            print(issue["code"], issue["detail"])
        for step in result["schedule"] or []:
            print(f"{step['start_ms']} ms • {step['answer']} pour {step['impact_ms']} ms"
                  f" • énergie restante {step['energy_left']}")
        if result["schedule"] == []:
            print("Aucun impact déclaré • pression seule")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
