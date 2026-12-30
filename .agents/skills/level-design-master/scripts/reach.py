"""Vérifier des gestes complets en vue subjective, avec une ou deux mains."""

import itertools
import math

from audit import check, fields, named, number
from design_cli import finish, run

SIDES = {"left": "gauche", "right": "droite"}
ZERO = (0, 0, 0)


def group(data, low, high, label):
    check(isinstance(data, dict) and low <= len(data) <= high and all(map(named, data)),
          f"De {low} à {high} entrées nommées • {label}")


def vector(point):
    check(isinstance(point, list) and len(point) == 3 and
          all(type(v) in (float, int) and abs(v) <= 1e6 for v in point), "Coordonnées 3D requises")
    return point


def validate_grips(grips):
    group(grips, 1, 2, "Prises")
    steps = set()
    for key, grip in grips.items():
        fields(grip, "path", "side", key)
        if "side" in grip:
            check(grip["side"] in ("left", "right"), f"Main inconnue • {key}")
        points = grip["path"]
        check(isinstance(points, list) and 1 <= len(points) <= 64, f"De 1 à 64 poses • {key}")
        for p in points:
            vector(p)
        steps.add(len(points))
    check(len(steps) == 1, "Synchroniser les deux gestes en répétant les poses tenues")
    return len(grips) * steps.pop()


def validate(plan):
    fields(plan, "name unit blocks profiles tasks", "", "Gestes")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    group(plan["blocks"], 0, 64, "Obstacles")
    for key, bounds in plan["blocks"].items():
        check(isinstance(bounds, list) and len(bounds) == 2 and
              all(a < b for a, b in zip(vector(bounds[0]), vector(bounds[1]))),
              f"Boîte invalide • {key}")
    group(plan["profiles"], 1, 16, "Profils")
    for name, profile in plan["profiles"].items():
        fields(profile, "radius hands", "", name)
        check(number(profile["radius"], name, True) <= 1e6, "Rayon hors limites")
        hands = profile["hands"]
        group(hands, 1, 2, "Mains")
        check(hands.keys() <= SIDES.keys(), "Main inconnue")
        for side, hand in hands.items():
            fields(hand, "shoulder ready reach", "", side)
            vector(hand["shoulder"])
            vector(hand["ready"])
            check(number(hand["reach"], name, True) <= 1e6, "Portée hors limites")
    group(plan["tasks"], 1, 100, "Tâches")
    steps = 0
    for name, task in plan["tasks"].items():
        fields(task, "grips", "offsets alternatives", name)
        offsets, alternatives = task.get("offsets", {}), task.get("alternatives", {})
        group(offsets, 0, 32, "Déplacements")
        group(alternatives, 0, 16, "Commandes alternatives")
        for p in offsets.values():
            check(any(vector(p)), "Déplacement nul")
        steps += (1 + len(offsets)) * validate_grips(task["grips"])
        steps += sum(validate_grips(g) for g in alternatives.values())
    check(steps * len(plan["profiles"]) * (1 + len(plan["blocks"])) <= 120000,
          "Trop de gestes simultanés à tester. Séparer les postes.")


def segment_gap(a, b, bounds):
    """Distance exacte entre segment et boîte. Sur chaque intervalle le carré est quadratique."""
    low, high = bounds
    delta = [y-x for x, y in zip(a, b)]
    cuts = {0.0, 1.0}
    for x, d, lo, hi in zip(a, delta, low, high):
        if d:
            for face in (lo, hi):
                t = (face-x)/d
                if 0 < t < 1:
                    cuts.add(t)
    times = sorted(cuts)
    best = math.inf
    for left, right in zip(times, times[1:]):
        mid = (left+right)/2
        lines = []
        for x, d, lo, hi in zip(a, delta, low, high):
            value = x + d*mid
            if value < lo:
                lines.append((x-lo, d))
            elif value > hi:
                lines.append((x-hi, d))
        norm = sum(d*d for x, d in lines)
        t = -sum(x*d for x, d in lines)/norm if norm else left
        where = max(left, min(right, t))
        best = min(best, math.hypot(*(x+d*where for x, d in lines)))
    return best


def assess(profile, grips, blocks, offset=ZERO):
    reasons, options = [], []
    radius = profile["radius"]
    for chosen in itertools.permutations(sorted(profile["hands"]), len(grips)):
        if any(grip.get("side", side) != side for side, grip in zip(chosen, grips.values())):
            continue
        tracks, reserves, errors = [], [], []
        for side, (name, grip) in zip(chosen, grips.items()):
            hand = profile["hands"][side]
            path = [hand["ready"]] + [[a+b for a, b in zip(p, offset)] for p in grip["path"]]
            tracks.append(path)
            reserve = hand["reach"] - max(math.dist(p, hand["shoulder"]) for p in path)
            reserves.append(reserve)
            label = f"{name} • main {SIDES[side]}"
            if reserve < -1e-10:
                errors.append(f"{label} • portée dépassée de {-reserve:.3g}")
            for obj, area in blocks.items():
                if any(segment_gap(a, b, area) <= radius + 1e-10 for a, b in zip(path, path[1:])):
                    errors.append(f"{label} • contact avec {obj}")
        if len(tracks) == 2:
            relative = [[p-q for p, q in zip(a, b)] for a, b in zip(*tracks)]
            if any(segment_gap(a, b, (ZERO, ZERO)) <= 2*radius + 1e-10
                   for a, b in zip(relative, relative[1:])):
                errors.append("Les deux contrôleurs se touchent pendant le geste")
        if not errors:
            options.append(dict(possible=True, hands=dict(zip(grips, chosen)),
                                reserve=max(0, min(reserves)), reasons=[]))
        reasons.extend(errors)
    if options:
        return max(options, key=lambda x: x["reserve"])
    return dict(possible=False, hands=None, reserve=None, reasons=sorted(set(reasons)) or
                ["Nombre de mains ou côté imposé incompatible avec le profil"])


def audit(plan):
    validate(plan)
    tasks, issues = {}, []

    def attempt(grips, offset=ZERO):
        return {key: assess(profile, grips, plan["blocks"], offset)
                for key, profile in plan["profiles"].items()}

    for name, task in plan["tasks"].items():
        profiles = attempt(task["grips"])
        failed = [key for key, row in profiles.items() if not row["possible"]]
        result = tasks[name] = dict(profiles=profiles, correction=None)
        if not failed:
            continue
        # Préférer le moindre déplacement admissible, puis le premier accès alternatif commun.
        candidates = sorted(task.get("offsets", {}).items(), key=lambda item: (math.hypot(*item[1]), item[0]))
        fixes = [("move", key, delta, task["grips"]) for key, delta in candidates]
        fixes += [("alternate", key, None, g) for key, g in task.get("alternatives", {}).items()]
        for method, key, delta, grips in fixes:
            corrected = attempt(grips, delta or ZERO)
            if all(row["possible"] for row in corrected.values()):
                result["correction"] = dict(method=method, label=key, offset=delta, profiles=corrected)
                break
        fix = result["correction"]
        detail = f"{name} • inaccessible pour {', '.join(failed)} • "
        detail += f"essayer {fix['label']}" if fix else "aucune correction commune parmi les variantes"
        issues.append(dict(code="GESTURE_CHANGE" if fix else "NO_GESTURE", detail=detail))
    return finish(plan["name"], issues, unit=plan["unit"], tasks=tasks)


def render(r):
    lines = []
    for key, task in r["tasks"].items():
        for name, result in task["profiles"].items():
            if result["possible"]:
                text = ", ".join(f"{grip} main {SIDES[side]}" for grip, side in result["hands"].items())
                text += f" • réserve de portée {result['reserve']:.3g} {r['unit']}"
            else:
                text = " • ".join(result["reasons"])
            lines.append(f"{key} • {name} • {text}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
