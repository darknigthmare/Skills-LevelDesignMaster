"""Vérifier les décisions et les respirations sur une horloge de jeu actif."""

from audit import check, fields, named
from design_cli import finish, integer, run


def audit(plan):
    fields(plan, "name phases decisions targets", "match_route", "Rythme")
    check(named(plan["name"]), "Nom requis")
    if "match_route" in plan:
        check(plan["match_route"] in ("main", "rush", "explore"), "Parcours de référence invalide")
    t = plan["targets"]
    fields(t, "max_gap_s window_s max_in_window max_peak_s min_rest_s max_repeat", "", "Cibles")
    for key, v in t.items():
        integer(v, key, 0 if key == "min_rest_s" else 1)

    phases, decisions = plan["phases"], plan["decisions"]
    check(isinstance(phases, list) and phases, "Liste de phases non vide requise")
    check(isinstance(decisions, list), "Liste de décisions requise")
    spans, peaks, ids, issues = [], [], set(), []
    elapsed = passive = rest = longest_rest = 0

    def flag(code, detail):
        issues.append(dict(code=code, detail=detail))

    for phase in phases:
        fields(phase, "id active_s intensity", "passive_s", "Phase")
        key = phase["id"]
        check(named(key) and key not in ids, "Identifiant de phase vide ou répété")
        ids.add(key)
        length = integer(phase["active_s"], key, 1)
        intensity = integer(phase["intensity"], key, 0, 5)
        passive += integer(phase.get("passive_s", 0), key)
        end = elapsed + length
        spans.append(dict(id=key, start_s=elapsed, end_s=end, intensity=intensity))
        if intensity >= 4:
            if peaks and peaks[-1]["end_s"] == elapsed:
                peaks[-1]["end_s"] = end
            else:
                if peaks and longest_rest < t["min_rest_s"]:
                    flag("NO_REST", f"Avant {key} • répit continu de {longest_rest} s "
                         f"pour {t['min_rest_s']} s demandées")
                peaks.append(dict(start_s=elapsed, end_s=end, rest_before_s=longest_rest if peaks else None))
            rest = longest_rest = 0
        elif intensity <= 1:
            rest += length
            longest_rest = max(longest_rest, rest)
        else:
            rest = 0
        elapsed = end
    for peak in peaks:
        peak["duration_s"] = peak["end_s"] - peak["start_s"]
        if peak["duration_s"] > t["max_peak_s"]:
            flag("PLATEAU", f"De {peak['start_s']} à {peak['end_s']} s • pression forte sans interruption")

    times, verbs = [], []
    left, crowd = 0, dict(count=0, first_s=None, last_s=None)
    for d in decisions:
        fields(d, "at_s verb", "", "Décision")
        at = integer(d["at_s"], "at_s", 0, elapsed-1)
        check(named(d["verb"]) and (not times or at >= times[-1]),
              "Verbe manquant ou décisions non chronologiques")
        times.append(at)
        verbs.append(d["verb"].strip().casefold())
        # Fenêtre glissante [t, t + largeur). Deux décisions simultanées comptent séparément.
        while at - times[left] >= t["window_s"]:
            left += 1
        if len(times) - left > crowd["count"]:
            crowd = dict(count=len(times)-left, first_s=times[left], last_s=at)
    if crowd["count"] > t["max_in_window"]:
        flag("BURST", f"{crowd['count']} décisions de {crowd['first_s']} à {crowd['last_s']} s "
             f"dans une fenêtre de {t['window_s']} s")
    gaps = list(zip([0]+times, times+[elapsed]))
    start, end = max(gaps, key=lambda span: span[1]-span[0])
    if end - start > t["max_gap_s"]:
        flag("LULL", f"De {start} à {end} s • {end-start} s sans décision déclarée")

    # Une boucle de verbes A B A B échappe à un test de doublon élémentaire.
    best = None
    for size in range(1, min(4, len(verbs)//2)+1):
        matched = 0
        for i in range(size, len(verbs)):
            matched = matched + 1 if verbs[i] == verbs[i-size] else 0
            copies = 1 + matched // size
            if copies > 1 and (best is None or copies > best["copies"]):
                j = i + 1 - copies*size
                best = dict(start_s=times[j], end_s=times[i], pattern=verbs[j:j+size], copies=copies)
    if best and best["copies"] > t["max_repeat"]:
        flag("ROUTINE", f"Dès {best['start_s']} s • {' → '.join(best['pattern'])} "
             f"répété {best['copies']} fois. Vérifier ce qui change pour le joueur")
    return finish(plan["name"], issues, active_s=elapsed, passive_s=passive, phases=spans, peaks=peaks,
                  decisions=decisions, busiest=crowd, repeat=best, match_route=plan.get("match_route"),
                  longest_gap=dict(start_s=start, end_s=end, duration_s=end-start))


def render(r):
    return (f"{r['active_s']} s actives • {r['passive_s']} s passives • {len(r['decisions'])} décisions\n"
            f"Intervalle maximal de {r['longest_gap']['duration_s']} s • "
            f"{r['busiest']['count']} décisions dans la fenêtre la plus dense • {len(r['peaks'])} pics")


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
