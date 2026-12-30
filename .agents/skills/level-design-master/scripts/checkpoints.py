"""Chercher le minimum de reprises sûres sur un parcours et vérifier les restaurations."""

from bisect import bisect_right

from audit import check, fields, named
from design_cli import finish, integer, run


def validate(plan):
    fields(plan, "name duration_s max_retry_s saves failures", "max_new match_route", "Reprises")
    check(named(plan["name"]), "Nom requis")
    if "match_route" in plan:
        check(plan["match_route"] in ("main", "rush", "explore"), "Parcours de référence invalide")
    duration = integer(plan["duration_s"], "duration_s", 1)
    integer(plan["max_retry_s"], "max_retry_s", 1)
    integer(plan.get("max_new", 0), "max_new")
    saves, failures = plan["saves"], plan["failures"]
    check(isinstance(saves, list) and 1 <= len(saves) <= 1500, "De 1 à 1 500 emplacements")
    check(isinstance(failures, list) and 1 <= len(failures) <= 50_000, "De 1 à 50 000 échecs")
    for rows, label in ((saves, "reprise"), (failures, "échec")):
        ids = set()
        for row in rows:
            if rows is saves:
                fields(row, "id at_s existing safe load_s", "expected restored", label)
                integer(row["at_s"], "at_s", 0, duration-1)
                integer(row["load_s"], "load_s")
                check(type(row["existing"]) is bool and type(row["safe"]) is bool, "État de reprise invalide")
                if "expected" in row or "restored" in row:
                    check(row["existing"] and "expected" in row and "restored" in row,
                          "Comparer deux états sur une reprise existante")
                    for k in ("expected", "restored"):
                        values = row[k]
                        check(isinstance(values, dict) and all(named(v) for v in values) and
                              all(type(v) in (str, bool, int) for v in values.values()),
                              "État invalide • utiliser des entiers, booléens ou textes")
                    check(row["expected"], "Au moins une valeur attendue")
            else:
                fields(row, "id at_s", "count", label)
                integer(row["at_s"], "at_s", 1, duration)
                integer(row.get("count", 1), "count", 1)
            check(named(row["id"]) and row["id"] not in ids, f"Identifiant de {label} vide ou répété")
            ids.add(row["id"])
    saves = sorted(saves, key=lambda row: row["at_s"])
    check(len({row["at_s"] for row in saves}) == len(saves), "Deux reprises au même instant")
    check(saves[0]["at_s"] == 0 and saves[0]["existing"], "Reprise de départ requise à zéro")
    return saves, sorted(failures, key=lambda row: row["at_s"])


def optimize(saves, failures, cap):
    # Un échec au seuil survient avant l'enregistrement. Le coût d'un tronçon
    # (a,b] est calculé par différence de deux sommes préfixes pondérées.
    times = [f["at_s"] for f in failures]
    counts, weighted = [0], [0]
    for f in failures:
        weight = f.get("count", 1)
        counts.append(counts[-1] + weight)
        weighted.append(weighted[-1] + weight*f["at_s"])
    nodes = [s for s in saves if s["safe"]]
    limits = [bisect_right(times, s["at_s"]) for s in nodes] + [len(times)]
    n = len(nodes)
    costs, parents = {0: (0, 0)}, {}
    for i, current in enumerate(nodes):
        if i not in costs:
            continue
        start = limits[i]
        offset = current["load_s"] - current["at_s"]
        for j in range(i+1, n+1):
            end = limits[j]
            if end > start and times[end-1] + offset > cap:
                break
            extra = int(j < n and not nodes[j]["existing"])
            loss = weighted[end]-weighted[start] + offset*(counts[end]-counts[start])
            candidate = (costs[i][0]+extra, costs[i][1]+loss)
            if j not in costs or candidate < costs[j]:
                costs[j], parents[j] = candidate, i
            if j < n and nodes[j]["existing"]:
                break
    if n not in costs:
        return None
    added, pos = [], n
    while pos:
        pos = parents[pos]
        if not nodes[pos]["existing"]:
            added.append(nodes[pos]["id"])
    return dict(add=added[::-1], minimum_new=costs[n][0], weighted_retry_s=costs[n][1])


def audit(plan):
    saves, failures = validate(plan)
    issues, untested, active = [], [], []
    unsafe = False
    for save in saves:
        if not save["existing"]:
            continue
        active.append(save)
        if not save["safe"]:
            unsafe = True
            issues.append(dict(code="UNSAFE_SAVE", detail=f"{save['id']} • reprise dangereuse"))
        if "expected" not in save:
            untested.append(save["id"])
            continue
        expected, actual = save["expected"], save["restored"]
        changed = sorted(k for k in expected.keys() | actual.keys()
                         if type(expected.get(k)) is not type(actual.get(k)) or expected.get(k) != actual.get(k))
        if changed:
            issues.append(dict(code="SAVE_STATE", detail=save["id"] + " • " + ", ".join(changed)))
    rows, current, total = [], 0, 0
    for f in failures:
        while current+1 < len(active) and active[current+1]["at_s"] < f["at_s"]:
            current += 1
        save = active[current]
        replay = f["at_s"] - save["at_s"]
        delay = replay + save["load_s"]
        total += f.get("count", 1)*delay
        rows.append(dict(failure=f["id"], save=save["id"], replay_s=replay, retry_s=delay))
    worst = max(rows, key=lambda row: row["retry_s"])
    cap = plan["max_retry_s"]
    if worst["retry_s"] > cap:
        issues.append(dict(code="RETRY", detail=f"{worst['failure']} • {worst['retry_s']} s depuis "
                           f"{worst['save']} avec rechargement pour {cap} s admises"))
    proposal = None if unsafe else optimize(saves, failures, cap)
    if not unsafe and proposal is None:
        issues.append(dict(code="SAVE_GAP", detail="Aucune combinaison des emplacements sûrs ne suffit"))
    if proposal and proposal["minimum_new"] > plan.get("max_new", len(saves)):
        issues.append(dict(code="SAVE_BUDGET", detail=f"{proposal['minimum_new']} ajouts nécessaires "
                           f"pour {plan['max_new']} admis"))
    return finish(plan["name"], issues, duration_s=plan["duration_s"], match_route=plan.get("match_route"),
                  attempts=rows, worst=worst, weighted_retry_s=total, proposal=proposal, untested=untested)


def render(r):
    text = f"Reprise maximale • {r['worst']['retry_s']} s • {r['worst']['failure']}"
    if r["proposal"]:
        text += "\nAjouts • " + (", ".join(r["proposal"]["add"]) or "aucun")
    if r["untested"]:
        text += "\nÉtats sans relevé • " + ", ".join(r["untested"])
    return text


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
