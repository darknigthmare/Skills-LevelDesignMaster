"""Vérifier la fenêtre d’impulsion d’un saut balistique 2D entre deux plateformes."""

import argparse
import json
import math
import sys
from pathlib import Path

from audit import check, fields, named, unique


def scalar(x, label, positive=False):
    check(type(x) in (float, int) and abs(x) <= 1e7 and (not positive or x >= 1e-6),
          f"Valeur hors limites • {label}")
    return x


def validate(plan):
    fields(plan, "name unit body gravity min_window_ms jumps", "edge_margin", "Plan")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    fields(plan["body"], "width height", "", "Gabarit")
    for k in ("width", "height"):
        scalar(plan["body"][k], k, True)
    scalar(plan["gravity"], "gravity", True)
    scalar(plan["min_window_ms"], "min_window_ms", True)
    check(scalar(plan.get("edge_margin", 0), "edge_margin") >= 0, "Marge négative")
    jumps = plan["jumps"]
    check(isinstance(jumps, dict) and jumps and all(map(named, jumps)), "Table de sauts requise")
    for key, jump in jumps.items():
        fields(jump, "takeoff landing speed launch_speed", "run_up run_out blocks", key)
        scalar(jump["launch_speed"], key + ".launch_speed", True)
        speed = scalar(jump["speed"], key + ".speed")
        check(abs(speed) >= 1e-6, "Vitesse horizontale nulle ou trop faible")
        for k in ("takeoff", "landing"):
            face = jump[k]
            check(isinstance(face, list) and len(face) == 3, f"Plateforme invalide • {key}.{k}")
            for n in face:
                scalar(n, key + "." + k)
            check(face[0] < face[1], f"Bords inversés ou confondus • {key}.{k}")
        start, end = jump["takeoff"], jump["landing"]
        check(start[1] <= end[0] if speed > 0 else start[0] >= end[1],
              f"Plateformes superposées ou sens du saut incorrect • {key}")
        for k in ("run_up", "run_out"):
            check(scalar(jump.get(k, 0), key + "." + k) >= 0, "Distance négative")
        blocks = jump.get("blocks", {})
        check(isinstance(blocks, dict) and all(map(named, blocks)), f"Obstacles invalides • {key}")
        for name, rect in blocks.items():
            check(isinstance(rect, list) and len(rect) == 4, f"Rectangle invalide • {name}")
            for n in rect:
                scalar(n, name)
            check(rect[0] < rect[2] and rect[1] < rect[3], f"Rectangle dégénéré • {name}")


def vertical_spans(low, high, launch, g, flight):
    """Intervalles de temps où le pied est strictement entre low et high."""
    cuts = {0.0, flight}
    for y in (low, high):
        if not math.isfinite(y):
            continue
        disc = launch*launch - 2*g*y
        if disc >= 0:
            s = launch + math.sqrt(disc)
            # La racine de montée évite la soustraction de deux vitesses presque égales.
            for t in (2*y/s, s/g):
                if 0 < t < flight:
                    cuts.add(t)
    times = sorted(cuts)
    for t0, t1 in zip(times, times[1:]):
        t = (t0 + t1)/2
        if low < t*(launch - g*t/2) < high:
            yield t0, t1


def subtract(left, right, forbidden):
    """Retirer des intervalles ouverts. Une tangence reste un point admissible."""
    cursor = left
    for a, b in sorted(forbidden):
        if b <= cursor or a >= right:
            continue
        if a >= cursor:
            yield cursor, a
        cursor = b
        if cursor > right:
            return
    yield cursor, right


def evaluate(plan, jump, issue):
    g = plan["gravity"]
    vx, vy = abs(jump["speed"]), jump["launch_speed"]
    sign = 1 if jump["speed"] > 0 else -1
    half, height = plan["body"]["width"]/2, plan["body"]["height"]
    inset = half + plan.get("edge_margin", 0)

    def orient(a, b):
        return [a, b] if sign > 0 else [-b, -a]

    x1, x2 = orient(*jump["takeoff"][:2])
    x3, x4 = orient(*jump["landing"][:2])
    base = jump["takeoff"][2]
    dy = jump["landing"][2] - base
    apex = vy*vy/(2*g)
    info = dict(apex_y=base+apex, flight_s=None, window_ms=0, windows=[], blockers=[],
                witness=None, status="impossible")
    if dy > apex and not math.isclose(dy, apex, rel_tol=1e-12):
        issue("HEIGHT", f"Plateforme à {dy:g} au-dessus du départ, hauteur maximale {apex:g}")
        return info
    flight = (vy + math.sqrt(max(0, vy*vy - 2*g*dy)))/g
    dx = vx*flight
    info["flight_s"] = flight
    lo, hi = x1 + inset + jump.get("run_up", 0), x2 - inset
    a, b = x3 + inset, x4 - inset - jump.get("run_out", 0)
    if lo > hi or a > b:
        side = "au départ" if lo > hi else "à la réception"
        issue("SUPPORT", f"Appui insuffisant {side} avec gabarit, marge et élan ou freinage")
        return info
    left, right = max(lo, a-dx), min(hi, b-dx)
    if left > right:
        mode = "trop court" if hi + dx < a else "trop long"
        issue("RANGE", f"Saut {mode} de {left-right:.4g} {plan['unit']} à vitesse constante")
        return info

    # Les deux supports sont solides sous leur face supérieure.
    hazards = [("socle de départ", x1, x2, -math.inf, 0),
               ("socle de réception", x3, x4, -math.inf, dy)]
    for name, (l, bottom, r, top) in jump.get("blocks", {}).items():
        hazards.append((name, *orient(l, r), bottom-base-height, top-base))
    forbidden = []
    for name, l, r, low, high in hazards:
        active = False
        for t0, t1 in vertical_spans(low, high, vy, g, flight):
            # Pour cette tranche du vol, projeter le rectangle sur l’axe des départs.
            lower, upper = l-half-vx*t1, r+half-vx*t0
            if upper > left and lower < right:
                forbidden.append((lower, upper))
                active = True
        if active:
            info["blockers"].append(name)
    for start, end in subtract(left, right, forbidden):
        info["windows"].append(dict(takeoff=orient(start, end), landing=orient(start+dx, end+dx),
                                    window_ms=(end-start)*1000/vx))
    if not info["windows"]:
        issue("COLLISION", "Arc bloqué • " + ", ".join(info["blockers"]))
        return info
    best = max(info["windows"], key=lambda w: w["window_ms"])
    duration = best["window_ms"]
    info["window_ms"] = duration
    info["witness"] = dict(takeoff_x=sum(best["takeoff"])/2, landing_x=sum(best["landing"])/2,
                           margin_ms=duration/2)
    tight = duration + 1e-8 < plan["min_window_ms"]
    info["status"] = "tight" if tight else "passable"
    if tight:
        issue("TIMING", f"Fenêtre continue de {duration:.3f} ms pour {plan['min_window_ms']:g} ms visées")
    return info


def audit(plan):
    validate(plan)
    issues, jumps = [], {}
    for key, jump in plan["jumps"].items():
        def issue(code, detail):
            issues.append(dict(code=code, detail=f"{key} • {detail}"))
        jumps[key] = evaluate(plan, jump, issue)
    return dict(name=plan["name"], unit=plan["unit"], status="review" if issues else "within_model",
                min_window_ms=plan["min_window_ms"], jumps=jumps, issues=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        report = audit(plan)
    except (ValueError, ArithmeticError, RecursionError, OSError) as exc:
        print(f"Saut invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(report["name"])
        for key, data in report["jumps"].items():
            print(f"{key} • {data['status']} • fenêtre {data['window_ms']:.2f} ms")
            if data["witness"]:
                w = data["witness"]
                print(f"  Essayer de {w['takeoff_x']:.4g} à {w['landing_x']:.4g} {plan['unit']}"
                      f" avec ±{w['margin_ms']:.2f} ms autour du centre")
        for i in report["issues"]:
            print(f"[{i['code']}] {i['detail']}")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
