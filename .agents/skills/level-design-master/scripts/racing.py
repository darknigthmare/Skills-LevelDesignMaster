"""Chronométrer un profil de course arcade en unités du jeu. Python 3.9+."""
import argparse
import json
import math
import sys
from bisect import bisect_right
from pathlib import Path

from audit import check, fields, named, number, unique


def exceeds(x, y):
    return x > y and not math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-10)


def validate(plan):
    fields(plan, "name loop accel brake lateral_accel reaction_s vehicle_width clearance sectors",
           "entry_speed finish min_lap_s max_lap_s min_pass_s", "Course")
    check(named(plan["name"]) and type(plan["loop"]) is bool, "Nom ou mode de course invalide")
    for k in ("accel", "brake", "lateral_accel", "vehicle_width", "min_lap_s", "max_lap_s", "min_pass_s"):
        if k in plan:
            number(plan[k], k, True)
    for k in ("reaction_s", "clearance"):
        number(plan[k], k)
    check(plan.get("min_lap_s", 0) <= plan.get("max_lap_s", math.inf), "Durées cibles inversées")
    if plan["loop"]:
        check("entry_speed" not in plan and "finish" not in plan, "Une boucle utilise un tour lancé")
    else:
        number(plan.get("entry_speed"), "entry_speed")
        if "finish" in plan:
            fields(plan["finish"], "speed_cap sight", "", "finish")
            for k, v in plan["finish"].items():
                number(v, "finish." + k)
    check(isinstance(plan["sectors"], list) and plan["sectors"], "Liste de secteurs vide ou invalide")
    ids = set()
    for i, s in enumerate(plan["sectors"]):
        fields(s, "id length width speed_cap sight", "radius grip accel overtake", f"Secteur {i + 1}")
        key = s["id"]
        check(named(key) and key not in ids, f"Identifiant vide ou dupliqué au secteur {i + 1}")
        ids.add(key)
        for k in ("length", "width", "speed_cap", "radius", "grip", "accel"):
            if k in s:
                number(s[k], key + "." + k, True)
        number(s["sight"], key + ".sight")
        check("grip" not in s or "radius" in s, f"{key} • grip requiert radius")
        check(type(s.get("overtake", False)) is bool, f"{key} • overtake doit être booléen")


def speeds(plan):
    """Propager les bornes sur le carré de la vitesse aux jonctions."""
    sectors, loop = plan["sectors"], plan["loop"]
    caps = []
    for s in sectors:
        limit = s["speed_cap"] ** 2
        if "radius" in s:
            limit = min(limit, s["radius"] * s.get("grip", 1) * plan["lateral_accel"])
        caps.append(number(limit, "plafond de vitesse au carré", True))
    bounds = [min(left, right) for left, right in zip(caps, caps[1:])]
    if loop:
        bounds.insert(0, min(caps[-1], caps[0]))
    else:
        bounds.insert(0, min(caps[0], plan["entry_speed"] ** 2))
        end = plan.get("finish", {}).get("speed_cap", sectors[-1]["speed_cap"])
        bounds.append(min(caps[-1], end ** 2))
    # Les coûts sont positifs. Un chemin contraignant est monotone et traverse
    # la ligne au plus une fois. Deux balayages par sens suffisent sur la boucle.
    for forward in (True, False):
        for _ in range(2 if loop else 1):
            order = range(len(sectors)) if forward else reversed(range(len(sectors)))
            for i in order:
                j = (i + 1) % len(bounds)
                src, dst = (i, j) if forward else (j, i)
                s = sectors[i]
                rate = s.get("accel", plan["accel"]) if forward else plan["brake"]
                bounds[dst] = min(bounds[dst], bounds[src] + 2 * rate * s["length"])
    if loop:
        bounds.append(bounds[0])
    return caps, bounds


def profile(plan, caps, bounds):
    """Intégrer chaque montée, palier et freinage, y compris les pointes entre bornes."""
    rows, phases = [], []
    t, x = 0.0, 0.0
    b = plan["brake"]
    for i, s in enumerate(plan["sectors"]):
        u, v = bounds[i:i + 2]
        a, length = s.get("accel", plan["accel"]), s["length"]
        peak = min(caps[i], (b * u + a * v + 2 * a * b * length) / (a + b))
        peak = max(peak, u, v)
        number(peak, "vitesse de pointe au carré", True)
        up = (peak - u) / (2 * a)
        down = (peak - v) / (2 * b)
        cruise = max(0, length - up - down)
        entry, top, exit_speed = map(math.sqrt, (u, peak, v))
        start_t = t
        for distance, initial, final, rate in ((up, entry, top, a), (cruise, top, top, 0),
                                                (down, top, exit_speed, -b)):
            if distance > 0:
                phases.append((t, x, initial, rate))
                t += 2 * distance / (initial + final)
                x += distance
        check(math.isfinite(t) and t > start_t and math.isfinite(x), "Échelle numérique hors limites")
        rows.append(dict(id=s["id"], entry_speed=entry, peak_speed=top, exit_speed=exit_speed,
                         cap=math.sqrt(caps[i]), time_s=t - start_t, end_s=t, end_distance=x,
                         brake_distance=down, brake_s=2 * down / (top + exit_speed)))
    return rows, phases


def braking(plan, rows, phases, report):
    """Retrouver l'annonce requise pour chaque séquence de freinage continue."""
    checks = []
    lap, length = rows[-1]["end_s"], rows[-1]["end_distance"]
    times = [phase[0] for phase in phases]
    loop, n = plan["loop"], len(rows)
    full = [math.isclose(r["brake_distance"], s["length"], rel_tol=1e-10)
            for r, s in zip(rows, plan["sectors"])]
    for i, row in enumerate(rows):
        j = (i + 1) % n
        finish = not loop and i + 1 == n
        if (not exceeds(row["brake_s"], 0) or (not finish and full[j])
                or (finish and "finish" not in plan)):
            continue
        target = plan["finish"] if finish else plan["sectors"][j]
        key = "Arrivée" if finish else target["id"]
        duration, distance = row["brake_s"], row["brake_distance"]
        k = i
        while full[k] and (loop or k > 0):
            k = (k - 1) % n
            if k == i:
                break
            duration += rows[k]["brake_s"]
            distance += rows[k]["brake_distance"]
        # Remonter le temps sur le profil exact, même si le signal doit se
        # trouver dans une accélération ou avant le passage de la ligne.
        required = None
        lookback = duration + plan["reaction_s"]
        if not exceeds(lookback, lap if loop else row["end_s"]):
            marker_t = row["end_s"] - lookback
            wrap = loop and marker_t < 0
            marker_t = max(0, marker_t + (lap if wrap else 0))
            t0, x0, speed, rate = phases[bisect_right(times, marker_t) - 1]
            dt = marker_t - t0
            marker_x = x0 + speed * dt + rate * dt * dt / 2
            required = max(distance, row["end_distance"] + (length if wrap else 0) - marker_x)
        sight = min(target["sight"], length if loop else row["end_distance"])
        checks.append(dict(target=key, sight=sight, brake_distance=distance, required_sight=required))
        if exceeds(distance, sight):
            report("BRAKING", f"{key} • {sight:.3g} unités visibles pour {distance:.3g} de freinage seul")
        elif required is None:
            report("REACTION", f"{key} • annonce nécessaire avant le départ ou plus d’un tour à l’avance")
        elif exceeds(required, sight):
            report("REACTION", f"{key} • annonce à {sight:.3g} unités, il en faut {required:.3g} avec réaction")
    return checks


def widths(plan, rows, report):
    passes = []
    for i, s in enumerate(plan["sectors"]):
        cars = 2 if s.get("overtake") else 1
        needed = cars * plan["vehicle_width"] + (cars + 1) * plan["clearance"]
        fits = not exceeds(needed, s["width"])
        if not fits:
            report("WIDTH", f"{s['id']} • {s['width']:.3g} unités pour {cars} véhicule(s), "
                   f"largeur requise {needed:.3g}")
        if rows:
            rows[i]["required_width"] = needed
            passes.append(rows[i]["time_s"] if cars == 2 and fits else 0)
    if not rows:
        return None
    run = best = 0
    for seconds in passes * (2 if plan["loop"] else 1):
        run = run + seconds if seconds else 0
        best = max(best, run)
    best = min(best, rows[-1]["end_s"])
    if exceeds(plan.get("min_pass_s", 0), best):
        report("PASS", f"Dépassement • fenêtre continue de {best:.3g} s pour {plan['min_pass_s']:.3g} s visées")
    return best


def audit(plan):
    validate(plan)
    issues = []

    def report(code, detail):
        issues.append(dict(code=code, detail=detail))

    caps, bounds = speeds(plan)
    distance = sum(s["length"] for s in plan["sectors"])
    lap, rows, checks = None, [], []
    if not plan["loop"] and exceeds(plan["entry_speed"], math.sqrt(bounds[0])):
        report("ENTRY_BRAKE", f"Départ à {plan['entry_speed']:.3g} • maximum réalisable "
               f"{math.sqrt(bounds[0]):.3g} avant la prochaine contrainte")
    else:
        rows, phases = profile(plan, caps, bounds)
        lap = rows[-1]["end_s"]
        checks = braking(plan, rows, phases, report)
        if exceeds(plan.get("min_lap_s", 0), lap):
            report("SHORT", f"{lap:.3g} s sous le minimum de {plan['min_lap_s']:.3g} s")
        if exceeds(lap, plan.get("max_lap_s", math.inf)):
            report("LONG", f"{lap:.3g} s au-dessus du maximum de {plan['max_lap_s']:.3g} s")
    longest = widths(plan, rows, report)
    return dict(name=plan["name"], status="review" if issues else "within_model", issues=issues,
                lap_s=lap, distance=distance, sectors=rows, braking=checks, longest_pass_s=longest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(plan)
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"Plan invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        duration = "impossible" if result["lap_s"] is None else f"{result['lap_s']:.2f} s"
        print(f"{result['name']} • {result['status']} • {result['distance']:.8g} unités • {duration}")
        for issue in result["issues"]:
            print(issue["code"], issue["detail"])
        for r in result["sectors"]:
            print(f"{r['id']} • {r['time_s']:.2f} s • entrée {r['entry_speed']:.2f}"
                  f" • pointe {r['peak_speed']:.2f} • sortie {r['exit_speed']:.2f}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
