"""Comparer une mission à des références du même jeu, à profil et contexte constants."""

from math import isclose
from statistics import median
from audit import check, fields, named, number
from design_cli import finish, integer, run
from playtests import PROFILES, SOURCES, group_runs


def sample(group, spec):
    fields(group, "level build context runs", "", "Niveau")
    check(all(named(group[k]) for k in ("level", "build", "context")), "Niveau, contexte et version requis")
    check(isinstance(group["runs"], list) and 1 <= len(group["runs"]) <= 20000, "Lot de parties vide ou trop grand")
    groups = group_runs(group["runs"])
    key = spec["profile"], spec["source"]
    check(set(groups) == {key} and group["context"] == spec["context"], "Profil, origine ou contexte différent")
    rows = groups[key]
    check(all(0 < r["elapsed_s"] <= 1e7 for r in rows), "Durée de partie invalide")
    wins = [r for r in rows if r["outcome"] == "completed"]
    check(all(r["main_s"] > 0 for r in wins), "Fin sans temps de jeu principal")
    return dict(level=group["level"], build=group["build"], attempts=len(rows), completed=len(wins),
                completion_pct=100*len(wins)/len(rows),
                median_s=median(r["main_s"] for r in wins) if wins else None,
                shortest_s=min((r["main_s"] for r in wins), default=None),
                overhead_s=median(r["nonplay_s"]+r["replay_s"] for r in wins) if wins else None)


def audit(spec):
    fields(spec, "name profile source context provenance references candidate targets", "", "Références")
    check(named(spec["name"]) and named(spec["context"]) and spec["profile"] in tuple(PROFILES)
          and spec["source"] in tuple(SOURCES) and spec["provenance"] in ("game", "synthetic"),
          "Nom, profil, origine et contexte requis")
    t = spec["targets"]
    fields(t, "min_wins min_ratio_pct max_ratio_pct min_completion_pct", "min_shortest_pct", "Cibles")
    integer(t["min_wins"], "min_wins", 1, 20000)
    check(number(t["min_ratio_pct"], "min_ratio_pct", True) <= number(t["max_ratio_pct"], "max_ratio_pct") <= 1000,
          "Ratios incohérents")
    for k in ("min_completion_pct", "min_shortest_pct"):
        check(number(t.get(k, 0), k) <= 100, "Pourcentage invalide")
    refs = spec["references"]
    check(isinstance(refs, list) and 2 <= len(refs) <= 100, "Sélectionner de 2 à 100 niveaux de référence")
    observed = sample(spec["candidate"], spec)
    baseline = [sample(s, spec) for s in refs]
    check(len({s["level"].strip().casefold() for s in baseline+[observed]}) == len(baseline)+1,
          "Un même niveau ne peut pas se servir de référence ni être compté plusieurs fois")
    issues, incomplete = [], False
    for s in baseline+[observed]:
        if s["completed"] < t["min_wins"]:
            issues.append(dict(code="BENCH_SAMPLE", detail=f"{s['level']} • {s['completed']} fins sur "
                               f"{t['min_wins']} demandées"))
            incomplete = True
        if s["completion_pct"] < t["min_completion_pct"]:
            issues.append(dict(code="DROPOUT", detail=f"{s['level']} • {s['completion_pct']:.1f} % de fins"))
            if s is not observed:
                incomplete = True
    band = None
    if not incomplete:
        times = [s["median_s"] for s in baseline]
        center = median(times)
        low, high = (center*t[k]/100 for k in ("min_ratio_pct", "max_ratio_pct"))
        fast = median(s["shortest_s"] for s in baseline)
        floor = fast*t.get("min_shortest_pct", 0)/100
        value = observed["median_s"]
        check(low > 0 and center > 0 and value <= center*1e9, "Échelles de temps incompatibles")
        short = value < low and not isclose(value, low, rel_tol=1e-14)
        band = dict(reference_s=center, low_s=low, high_s=high, floor_s=floor,
                    delta_s=value-center, ratio_pct=value/center*100,
                    missing_s=low-value if short else 0, spread_s=median(abs(x-center) for x in times))
        if short:
            issues.append(dict(code="BENCH_SHORT", detail=f"Il manque {low-value:.2f} s actives à la médiane"))
        if value > high and not isclose(value, high, rel_tol=1e-14):
            issues.append(dict(code="BENCH_LONG", detail=f"La médiane dépasse la cible de {value-high:.2f} s"))
        if observed["shortest_s"] < floor and not isclose(observed["shortest_s"], floor, rel_tol=1e-14):
            issues.append(dict(code="BENCH_FAST", detail=f"Fin en {observed['shortest_s']:g} s sous {floor:g} s"))
    return finish(spec["name"], issues, context=spec["context"], provenance=spec["provenance"],
                  profile=spec["profile"], source=spec["source"], references=baseline, candidate=observed, band=band)


def render(r):
    b = r["band"]
    if not b:
        return "Échantillon insuffisant ou références à réexaminer"
    return (f"Médiane de référence • {b['reference_s']:g} s • intervalle {b['low_s']:g} à {b['high_s']:g} s\n"
            f"{r['candidate']['level']} • {r['candidate']['median_s']:g} s • {b['ratio_pct']:.1f} % de la référence")


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
