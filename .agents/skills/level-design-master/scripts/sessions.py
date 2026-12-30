"""Chronométrer les progrès et isoler les sorties obtenues par une commande répétée."""

from collections import Counter
from audit import check, fields, named, number
from design_cli import finish, integer, run
from playtests import PROFILES, SOURCES, group_runs

MODES = ("main", "optional", "replay", "wait", "load", "pause", "cinematic")


def summarize(attempt, targets):
    fields(attempt, "id profile source outcome spans", "", "Partie")
    ident = attempt["id"]
    check(named(ident), "Identifiant de partie manquant")
    check(isinstance(attempt["spans"], list) and 1 <= len(attempt["spans"]) <= 50000, "Découpage invalide")
    spans = attempt["spans"]
    check(attempt["profile"] in tuple(PROFILES) and attempt["source"] in tuple(SOURCES)
          and attempt["outcome"] in ("completed", "abandoned"), "Profil, origine ou résultat invalide")
    elapsed, times, areas, actions = 0, Counter(), Counter(), []
    for span in spans:
        fields(span, "zone mode until_ms", "action", ident)
        mode, zone = span["mode"], span["zone"]
        check(named(zone) and mode in MODES, "Zone ou type de temps invalide")
        end = integer(span["until_ms"], "until_ms", elapsed)
        check(end > elapsed or "action" in span, "Intervalle vide sans action")
        times[mode] += end - elapsed
        if mode == "main":
            areas[zone] += end - elapsed
        if "action" in span:
            action = span["action"]
            fields(action, "verb target effect", "", "Action acceptée")
            check(mode in MODES[:3] and all(map(named, action.values())), "Action invalide ou hors jeu")
            if mode == "main":
                actions.append(dict(action, zone=zone, at_ms=times["main"]))
        elapsed = end
    check(elapsed > 0, "Aucune durée mesurée")
    stamps = [0] + [e["at_ms"] for e in actions] + [times["main"]]
    gap = max(zip(stamps, stamps[1:]), key=lambda v: v[1]-v[0])
    longest, start = 0, 0
    chain = None
    for i, act in enumerate(actions):
        signature = tuple(act[k].strip().casefold() for k in ("zone", "verb", "target"))
        if i == 0 or signature != previous:
            start = i
        previous = signature
        if i+1-start > longest:
            longest = i+1-start
            chain = dict(verb=act["verb"], target=act["target"], zone=act["zone"], count=longest,
                         start_ms=actions[start]["at_ms"], end_ms=act["at_ms"])
    distinct = len({(a["zone"].strip().casefold(), a["target"].strip().casefold()) for a in actions})
    passive = sum(times[k] for k in MODES[3:])
    row = {k: attempt[k] for k in ("id", "profile", "source", "outcome")}
    row.update(main_s=times["main"]/1000, optional_s=times["optional"]/1000,
               replay_s=times["replay"]/1000, nonplay_s=passive/1000, elapsed_s=elapsed/1000)
    issues = []

    def flag(code, detail):
        issues.append(dict(code=code, detail=f"{ident} • {detail}"))

    if attempt["outcome"] == "completed":
        if times["main"] < targets["min_main_ms"]:
            flag("PLAY_SHORT", f"{times['main']} ms sur la voie principale, minimum de {targets['min_main_ms']} ms")
        if distinct < targets["min_targets"]:
            flag("FEW_TARGETS", f"Cibles distinctes • {distinct} sur {targets['min_targets']} attendues")
    if longest > targets["max_same"]:
        flag("SAME_INPUT", f"{chain['zone']} • {chain['verb']} sur {chain['target']} répété {longest} fois "
             f"entre {chain['start_ms']} et {chain['end_ms']} ms")
    if gap[1]-gap[0] > targets["max_gap_ms"]:
        flag("INPUT_GAP", f"De {gap[0]} à {gap[1]} ms sans action principale enregistrée")
    if passive*100 > elapsed*targets.get("max_passive_pct", 100):
        flag("PASSIVE", f"{passive*100/elapsed:.1f} % du temps hors jeu")
    return dict(row=row, times_ms=dict(times), areas_ms=dict(areas), actions=actions, distinct=distinct,
                chain=chain, longest_gap_ms=gap[1]-gap[0], passive_pct=passive*100/elapsed), issues


def audit(plan):
    fields(plan, "name build source targets attempts", "", "Sessions")
    check(named(plan["name"]) and named(plan["build"]) and plan["source"] in ("game", "synthetic"),
          "Nom, version et provenance requis")
    t = plan["targets"]
    fields(t, "min_main_ms min_targets max_same max_gap_ms", "max_passive_pct", "Cibles")
    for k in ("min_main_ms", "min_targets", "max_same", "max_gap_ms"):
        integer(t[k], k, int(k.startswith("max")))
    check(number(t.get("max_passive_pct", 100), "max_passive_pct") <= 100, "Pourcentage hors limites")
    attempts = plan["attempts"]
    check(isinstance(attempts, list) and 1 <= len(attempts) <= 5000, "De 1 à 5 000 parties")
    results, rows, issues, samples = [], [], [], 0
    for item in attempts:
        data, errors = summarize(item, t)
        samples += len(item["spans"])
        check(samples <= 200000, "Découper le lot par version ou profil")
        results.append(data)
        rows.append(data["row"])
        issues.extend(errors)
    group_runs(rows)
    check(len({r["profile"] for r in rows}) == 1, "Séparer les profils de parcours")
    wins = sum(r["outcome"] == "completed" for r in rows)
    if not wins:
        issues.append(dict(code="UNFINISHED", detail="Aucune fin observée dans le lot"))
    return finish(plan["name"], issues, source=plan["source"], build=plan["build"],
                  completed=wins, runs=rows, attempts=results)


def render(r):
    return "\n".join(f"{a['row']['id']} • {a['row']['main_s']:g} s principales sur {a['row']['elapsed_s']:g} s "
                     f"• actions {len(a['actions'])} • cibles {a['distinct']}" for a in r["attempts"])


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
