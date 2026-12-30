"""Croiser les rondes cycliques et les temps de traversée d’un niveau d’infiltration."""

from collections import Counter
import sys

from audit import check, fields, named
from design_cli import finish, integer, run

MAX_TERMS = 40_000


def validate(plan):
    fields(plan, "name horizon_ms min_margin_ms patrols route", "", "Infiltration")
    check(named(plan["name"]), "Nom requis")
    horizon = integer(plan["horizon_ms"], "horizon_ms", 1, 86_400_000)
    integer(plan["min_margin_ms"], "min_margin_ms")
    route = plan["route"]
    check(isinstance(route, list) and 1 <= len(route) <= 128, "Entre 1 et 128 traversées requises")
    areas = Counter()
    for i, stage in enumerate(route):
        fields(stage, "zone duration_ms", "refuge_ms" if i else "", f"route[{i}]")
        check(named(stage["zone"]), f"Zone manquante • route[{i}]")
        areas[stage["zone"]] += 1
        integer(stage["duration_ms"], "duration_ms", 1)
        integer(stage.get("refuge_ms", 0), "refuge_ms")
    patrols = plan["patrols"]
    check(isinstance(patrols, dict) and patrols and len(patrols) <= 128 and all(map(named, patrols)),
          "Entre 1 et 128 patrouilles nommées requises")
    periods = {area: [] for area in areas}
    workload = 0
    for key, patrol in patrols.items():
        fields(patrol, "period_ms watch", "offset_ms", key)
        period = integer(patrol["period_ms"], key, 1)
        offset = integer(patrol.get("offset_ms", 0), key, 0, period - 1)
        watch = patrol["watch"]
        check(isinstance(watch, dict) and watch and watch.keys() <= areas.keys(),
              f"Zone surveillée absente du parcours • {key}")
        for zone, spans in watch.items():
            check(isinstance(spans, list) and 1 <= len(spans) <= 128, f"Plages invalides • {zone}")
            workload += (horizon//period + 2) * len(spans) * areas[zone]
            check(workload <= MAX_TERMS, "Trop de cycles à croiser. Réduire l’horizon ou découper aux refuges")
            for span in spans:
                check(isinstance(span, list) and len(span) == 2, f"Plage attendue • {zone}")
                a = integer(span[0], zone, 0, period - 1)
                b = integer(span[1], zone, a+1, period)
                periods[zone].append((key, period, offset+a, offset+b))
    return periods


def safe_starts(horizon, duration, periods):
    """Les rondes sont fermées à gauche et ouvertes à droite. Les départs sont inclusifs."""
    intervals = []
    for _, period, start, end in periods:
        # Le cycle précédant zéro peut se poursuivre au début du relevé.
        for t in range(start-period, horizon, period):
            stop = min(t + end-start, horizon)
            if stop > 0:
                intervals.append((max(t, 0), stop))
    free, cursor = [], 0
    for start, stop in sorted(intervals) + [(horizon, horizon)]:
        if start-cursor >= duration:
            free.append([cursor, start-duration])
        cursor = max(cursor, stop)
    return free


def predecessors(free, following, duration, wait):
    """Intersecter les départs libres avec les départs compatibles avec l’étape suivante."""
    out, i, j = [], 0, 0
    while i < len(free) and j < len(following):
        a, b = free[i]
        x, y = following[j]
        lo, hi = max(a, x-duration-wait), min(b, y-duration)
        if lo <= hi:
            if out and lo <= out[-1][1]+1:
                out[-1][1] = max(out[-1][1], hi)
            else:
                out.append([lo, hi])
        if b <= y-duration:
            i += 1
        else:
            j += 1
    return out


def solve(route, openings, margin):
    """Décaler tout le parcours de ±marge en gardant les mêmes temps d’attente."""
    viable = [None] * len(route)
    count = 0
    for i in range(len(route)-1, -1, -1):
        possible = [[a+margin, b-margin] for a, b in openings[i] if a+margin <= b-margin]
        if i+1 < len(route):
            possible = predecessors(possible, viable[i+1], route[i]["duration_ms"],
                                    route[i+1].get("refuge_ms", 0))
        count += len(possible)
        check(count <= 160_000, "Trop de plages à propager. Réduire l’horizon ou découper aux refuges")
        viable[i] = possible
    return viable


def witness(route, viable):
    start = now = viable[0][0][0]
    steps = []
    for s, windows in zip(route, viable):
        entry = next(max(now, a) for a, b in windows if b >= now)
        check(entry-now <= s.get("refuge_ms", 0), "Attente incohérente avec le refuge")
        end = entry + s["duration_ms"]
        steps.append(dict(zone=s["zone"], wait_ms=entry-now, entry_ms=entry, end_ms=end))
        now = end
    return dict(start_ms=start, finish_ms=now, wait_ms=sum(s["wait_ms"] for s in steps), steps=steps)


def audit(plan):
    periods = validate(plan)
    horizon, route, target = plan["horizon_ms"], plan["route"], plan["min_margin_ms"]
    openings = [safe_starts(horizon, s["duration_ms"], periods[s["zone"]]) for s in route]
    sections = [dict(zone=s["zone"], watchers=sorted({p[0] for p in periods[s["zone"]]}),
                     free_starts_ms=windows) for s, windows in zip(route, openings)]
    active = sum(s["duration_ms"] for s in route)
    plain = solve(route, openings, 0)
    issues = []
    if not plain[0]:
        if active > horizon:
            issues.append(dict(code="SHORT_HORIZON", detail=f"{active} ms de marche pour {horizon} ms disponibles"))
        else:
            for i, windows in enumerate(openings):
                if not windows:
                    issues.append(dict(code="PATROL_BLOCK", detail=f"Étape {i+1} • {route[i]['zone']} • "
                                       f"aucune traversée de {route[i]['duration_ms']} ms"))
            if not issues:
                k = max(i for i, windows in enumerate(plain) if not windows)
                issues.append(dict(code="PATROL_SYNC", detail=f"Étape {k+1} • {route[k]['zone']} vers "
                                   f"{route[k+1]['zone']} • aucune jonction avec la suite du parcours"))
        return finish(plan["name"], issues, active_ms=active, sections=sections, starts_ms=[],
                      robust_starts_ms=[], max_margin_ms=None, solution=None)

    low, high, best = 0, (horizon-active)//2, plain
    while low < high:
        m = (low+high+1)//2
        trial = solve(route, openings, m)
        if trial[0]:
            best, low = trial, m
        else:
            high = m-1
    if low < target:
        issues.append(dict(code="PATROL_MARGIN", detail=f"Décalage maximal de ±{low} ms pour ±{target} ms visés"))
    robust = solve(route, openings, target)[0] if low >= target else []
    return finish(plan["name"], issues, active_ms=active, sections=sections, starts_ms=plain[0],
                  robust_starts_ms=robust, max_margin_ms=low, solution=witness(route, best))


def render(r):
    if not r["solution"]:
        return "Aucune traversée complète dans l’horizon observé"
    s = r["solution"]
    lines = [f"Départ à {s['start_ms']} ms • arrivée à {s['finish_ms']} ms • marge ±{r['max_margin_ms']} ms",
             f"Déplacement {r['active_ms']} ms • attente aux refuges {s['wait_ms']} ms"]
    for step in s["steps"]:
        lines.append(f"{step['zone']} • {step['entry_ms']} à {step['end_ms']} ms "
                     f"• attente avant entrée {step['wait_ms']} ms")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(run(audit, render, __doc__))
