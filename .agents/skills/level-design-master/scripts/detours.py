"""Mesurer les détours réellement imposés et tester un déplacement d’objectif."""

from audit import check, fields, named, number
from design_cli import finish, integer, run
import lockroute


def audit(spec):
    fields(spec, "name grid start exit goals targets", "candidates", "Détours")
    goals, t = spec["goals"], spec["targets"]
    check(isinstance(goals, dict) and 1 <= len(goals) <= 8 and all(map(named, goals)), "De 1 à 8 objectifs nommés")
    fields(t, "min_extra_steps max_repeat_pct", "max_extra_steps", "Cibles")
    low = integer(t["min_extra_steps"], "min_extra_steps")
    high = integer(t.get("max_extra_steps", 10**9), "max_extra_steps", low)
    check(number(t["max_repeat_pct"], "max_repeat_pct") <= 100, "Taux de retour invalide")
    candidates = spec.get("candidates", {})
    check(isinstance(candidates, dict) and candidates.keys() <= goals.keys(), "Objectif inconnu")
    for k, lst in candidates.items():
        check(isinstance(lst, list) and 1 <= len(lst) <= 128, "Liste de supports attendue • "+k)

    def plan(locations):
        return dict(name=spec["name"], grid=spec["grid"], start=spec["start"], exit=spec["exit"],
                    step_ms=1, min_ms=0, locks=[], required=sorted(locations),
                    keys={k: dict(at=at, use_ms=0) for k, at in locations.items()})

    def solve(locations):
        result = lockroute.audit(plan(locations))
        check(result["complete"], "Réduire le nombre d’objectifs")
        return result["compliant"]

    lockroute.prepare(plan(goals))
    n = sum(map(len, candidates.values()))
    work = (n+1)*(len(goals)+2)
    check(work*len(spec["grid"])*len(spec["grid"][0]) <= 12_000_000 and
          work*2**len(goals)*len(goals) <= 4_000_000, "Réduire le nombre de supports ou de cases")
    occupied = {tuple(p) for p in [spec["start"], spec["exit"], *goals.values()]}
    check(len(occupied) == len(goals)+2, "Objectifs, départ et sortie distincts requis")
    for key, points in candidates.items():
        seen = set()
        for point in points:
            lockroute.prepare(plan({key: point}))
            pos = tuple(point)
            check(pos not in occupied and pos not in seen, "Support occupé ou répété • "+key)
            seen.add(pos)
    direct, issues = solve({}), []

    def measure(locations):
        path = solve(locations)
        if not path:
            return None
        points = path["path"]
        return dict(path=points, steps=path["steps"], order=path["order"],
                    extra_steps=path["steps"]-direct["steps"],
                    repeat_pct=100*(len(points)-len(set(map(tuple, points))))/path["steps"])

    current = measure(goals) if direct else None
    if not current:
        issues.append(dict(code="DETOUR_BLOCKED", detail="Sortie ou objectif inaccessible"))
    else:
        delta = current["extra_steps"]
        if not low <= delta <= high:
            issues.append(dict(code="DETOUR_LENGTH", detail=f"{delta} pas de détour • minimum {low}"
                               + (f", maximum {high}" if "max_extra_steps" in t else "")))
        if current["repeat_pct"] > t["max_repeat_pct"]:
            issues.append(dict(code="DETOUR_REPEAT", detail=f"{current['repeat_pct']:.1f} % de pas répétés"))
    best, proposal, tested = None, None, 0
    if direct and issues and n:
        for key in sorted(candidates):
            for pos in sorted(candidates[key]):
                tested += 1
                a = measure({**goals, key: pos})
                if a and low <= a["extra_steps"] <= high and a["repeat_pct"] <= t["max_repeat_pct"]:
                    score = (a["repeat_pct"], a["extra_steps"], key, pos)
                    if best is None or score < best:
                        best = score
                        proposal = dict(goal=key, old=goals[key], new=pos, after=a)
        if not proposal:
            issues.append(dict(code="NO_DETOUR_FIX", detail=f"Aucune correction en un déplacement parmi {tested} essais"))
    return finish(spec["name"], issues, direct_steps=direct["steps"] if direct else None,
                  current=current, proposal=proposal, tested=tested)


def render(r):
    lines = [f"Sortie seule • {r['direct_steps']} pas" if r["direct_steps"] is not None else "Aucun chemin"]
    if r["current"]:
        a = r["current"]
        lines.append(f"Avec objectifs • {a['steps']} pas dont {a['extra_steps']} de détour • {a['repeat_pct']:.1f} % répétés")
    p = r["proposal"]
    if p:
        lines.append(f"{p['goal']} • {p['old']} → {p['new']} • {p['after']['steps']} pas")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
