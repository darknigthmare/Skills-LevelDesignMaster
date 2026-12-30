"""Redistribuer les objectifs d'une mission sur des supports testés à plusieurs vitesses."""

from audit import check, fields, named
from design_cli import finish, integer, run


def validate(spec):
    fields(spec, "name routes sites goals", "max_moves change_zone", "Objectifs")
    check(named(spec["name"]) and type(spec.get("change_zone", True)) is bool, "Nom ou règle de zone invalide")
    routes, sites, goals = (spec[k] for k in ("routes", "sites", "goals"))
    check(isinstance(routes, dict) and 1 <= len(routes) <= 8 and all(map(named, routes)), "De 1 à 8 trajets")
    for route, data in routes.items():
        fields(data, "end_ms min_gap_ms max_gap_ms", "", route)
        check(integer(data["min_gap_ms"], route, 1) <= integer(data["max_gap_ms"], route, 1),
              "Intervalles inversés")
        integer(data["end_ms"], route, 1)
    check(isinstance(sites, dict) and 1 <= len(sites) <= 500 and all(map(named, sites)), "De 1 à 500 supports")
    for site, data in sites.items():
        fields(data, "zone at_ms", "", site)
        check(named(data["zone"]) and isinstance(data["at_ms"], dict) and data["at_ms"].keys() <= routes.keys(),
              "Zone ou relevé inconnu")
        for r, t in data["at_ms"].items():
            integer(t, r, 1, routes[r]["end_ms"]-1)
    check(isinstance(goals, list) and 1 <= len(goals) <= 100, "De 1 à 100 objectifs")
    integer(spec.get("max_moves", len(goals)), "max_moves")
    seen, bound, previous = set(), 0, 1
    for g in goals:
        fields(g, "id current candidates", "fixed", "Objectif")
        options = g["candidates"]
        check(named(g["id"]) and g["id"] not in seen and named(g["current"]) and g["current"] in sites,
              "Objectif en double ou placement courant invalide")
        seen.add(g["id"])
        check(isinstance(options, dict) and options and options.keys() <= sites.keys()
              and type(g.get("fixed", False)) is bool, "Supports ou verrou invalides")
        for k, cost in options.items():
            integer(cost, k)
        bound += previous*len(options)
        previous = len(options)
    check(bound*len(routes) <= 5000000, "Découper le parcours autour des repères fixes")


def audit(spec):
    validate(spec)
    routes, sites, goals = (spec[k] for k in ("routes", "sites", "goals"))
    issues, rejected = [], {}

    def time(site, key, initial):
        if site is None:
            return 0 if initial else routes[key]["end_ms"]
        return sites[site]["at_ms"].get(key)

    def test(a, b):
        if a is not None and b is not None and spec.get("change_zone", True) and sites[a]["zone"] == sites[b]["zone"]:
            return "GOAL_ZONE", f"{a} et {b} dans {sites[a]['zone']}"
        for k, r in routes.items():
            x, y = time(a, k, True), time(b, k, False)
            label = f"{k} • {a or 'départ'} → {b or 'fin'}"
            if x is None or y is None:
                return "GOAL_MISSED_PATH", label + " • support absent sur le trajet"
            if y-x < r["min_gap_ms"] or y-x > r["max_gap_ms"]:
                return "GOAL_GAP", f"{label} • {y-x} ms pour {r['min_gap_ms']} à {r['max_gap_ms']} visées"
        return None

    def rows(path):
        result = []
        prev = None
        for i, site in enumerate(path+(None,)):
            gaps = {}
            for r in routes:
                x, y = time(prev, r, True), time(site, r, False)
                gaps[r] = None if x is None or y is None else y-x
            result.append(dict(goal=goals[i]["id"] if site else "Fin", site=site, gaps_ms=gaps))
            prev = site
        return result

    current = tuple(g["current"] for g in goals)
    for g in goals:
        if g["current"] not in g["candidates"]:
            issues.append(dict(code="UNFIT_SITE", detail=f"{g['id']} • support actuel incompatible"))
    for a, b in zip((None,)+current, current+(None,)):
        failure = test(a, b)
        if failure:
            issues.append(dict(code=failure[0], detail=failure[1]))

    # Une progression temporelle stricte interdit de réutiliser un support antérieur.
    frontier = {None: (0, 0, ())}
    blocked_at = None
    for g in goals:
        following = {}
        for site, price in g["candidates"].items():
            if g.get("fixed") and site != g["current"]:
                continue
            for prev, (moves, cost, path) in frontier.items():
                bad = test(prev, site)
                if bad:
                    rejected[bad[0]] = rejected.get(bad[0], 0)+1
                    continue
                moved = site != g["current"]
                score = (moves + int(moved), cost + (price if moved else 0), path+(site,))
                if site not in following or following[site] > score:
                    following[site] = score
        frontier = following
        if not frontier:
            blocked_at = g["id"]
            break
    finals = [score for site, score in frontier.items() if not test(site, None)]
    proposal = None
    if not finals:
        blocked_at = blocked_at or "Fin"
        issues.append(dict(code="NO_GOAL_LAYOUT", detail=f"Aucun enchaînement compatible • {blocked_at}"))
    else:
        moves, cost, path = min(finals)
        changes = [dict(goal=g["id"], old=g["current"], new=site) for g, site in zip(goals, path)
                   if g["current"] != site]
        proposal = dict(moves=moves, cost=cost, changes=changes, layout=rows(path))
        if moves > spec.get("max_moves", len(goals)):
            issues.append(dict(code="GOAL_BUDGET", detail=f"{moves} déplacements au minimum"))
    return finish(spec["name"], issues, current=rows(current), routes=list(routes),
                  proposal=proposal, blocked_at=blocked_at, rejected=rejected)


def render(r):
    p = r["proposal"]
    if not p:
        return f"Aucun placement compatible • {r['blocked_at']}"
    return (f"Déplacements • {p['moves']} • coût {p['cost']}\n" +
            " → ".join(v["site"] for v in p["layout"] if v["site"]))


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
