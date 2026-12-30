"""Budgéter les branches d'une campagne sans additionner ses alternatives ou ses quêtes annexes."""

from audit import check, fields, named
from design_cli import finish, integer, run


def tokens(values):
    check(isinstance(values, list) and all(map(named, values)) and len(values) == len(set(values)),
          "Liste de prérequis ou de gains invalide")
    return frozenset(values)


def validate(spec):
    fields(spec, "name min_s max_s chapters", "side initial", "Campagne")
    check(named(spec["name"]) and integer(spec["min_s"], "min_s", 1) <= integer(spec["max_s"], "max_s", 1),
          "Nom et limites de campagne invalides")
    chapters, side = spec["chapters"], spec.get("side", [])
    check(isinstance(chapters, list) and 1 <= len(chapters) <= 200 and
          isinstance(side, list) and len(side) <= 2000, "De 1 à 200 chapitres et jusqu’à 2 000 annexes")
    routes, ids, known = {}, set(), tokens(spec.get("initial", []))
    for chapter in chapters:
        fields(chapter, "id routes", "", "Chapitre")
        check(named(chapter["id"]) and chapter["id"] not in ids, "Chapitre vide ou en double")
        ids.add(chapter["id"])
        choices = chapter["routes"]
        check(isinstance(choices, list) and 1 <= len(choices) <= 32, "De 1 à 32 variantes par chapitre")
        new = set()
        for r in choices:
            fields(r, "id active_s", "needs grants", "Variante")
            key = r["id"]
            check(named(key) and key not in routes, "Variante vide ou réutilisée")
            if r["active_s"] is not None:
                integer(r["active_s"], key, 1)
            need = tokens(r.get("needs", []))
            check(need <= known, f"{key} • prérequis sans source antérieure dans la campagne")
            grant = tokens(r.get("grants", []))
            routes[key] = (need, grant)
            new.update(grant)
        known |= new
    extra = {}
    for item in side:
        fields(item, "id active_s", "", "Annexe")
        key = item["id"]
        check(named(key) and key not in routes and key not in extra, "Annexe en double ou comptée sur la voie principale")
        if item["active_s"] is not None:
            integer(item["active_s"], key, 1)
        extra[key] = item["active_s"]
    return routes, extra


def audit(spec):
    routes, extra = validate(spec)
    chapters = spec["chapters"]
    # Ne conserver que les gains qui conditionnent encore une décision future.
    future = [frozenset()] * (len(chapters)+1)
    for i in reversed(range(len(chapters))):
        future[i] = future[i+1].union(*(routes[r["id"]][0] for r in chapters[i]["routes"]))
    states = {(tokens(spec.get("initial", [])) & future[0], 0): (1, (0, ()), (0, ()))}
    used, issues, work = set(), [], 0
    trap = None
    for i, chapter in enumerate(chapters):
        following = {}
        for (access, unknown), (count, low, high) in states.items():
            moves = 0
            for r in chapter["routes"]:
                work += 1
                check(work <= 200000, "Trop de transitions. Séparer les actes et préserver les gains aux raccords")
                name = r["id"]
                needs, grants = routes[name]
                if not needs <= access:
                    continue
                moves += 1
                used.add(name)
                elapsed = r["active_s"] or 0
                state = ((access | grants) & future[i+1], unknown + int(r["active_s"] is None))
                lo = (low[0]+elapsed, low[1]+(name,))
                hi = (high[0]+elapsed, high[1]+(name,))
                n, old_lo, old_hi = following.get(state, (0, lo, hi))
                following[state] = (n+count, min(lo, old_lo), max(hi, old_hi))
                check(len(following) <= 10000, "Plus de 10 000 états dans un chapitre")
            if not moves and trap is None:
                trap = dict(after=list(low[1]), blocked_at=chapter["id"])
        states = following
    if trap:
        issues.append(dict(code="CHAPTER_TRAP", detail=" → ".join(trap["after"]+[trap["blocked_at"]]) +
                           " • aucune variante accessible au dernier chapitre indiqué"))
    unused = sorted(routes.keys()-used)
    if unused:
        issues.append(dict(code="UNUSED_ROUTE", detail="Variantes inaccessibles • " + ", ".join(unused)))
    shortest = longest = None
    complete = pending = 0
    gaps = []
    for (_, missing), (count, low, high) in sorted(states.items(), key=lambda item: item[0][1]):
        if not missing:
            complete += count
            if shortest is None or low[0] < shortest["s"]:
                shortest = dict(s=low[0], route=list(low[1]))
            if longest is None or high[0] > longest["s"]:
                longest = dict(s=high[0], route=list(high[1]))
        else:
            pending += count
            for fixed, path in dict.fromkeys((low, high)):
                gaps.append(dict(route=list(path), missing=missing, fixed_s=fixed,
                                 min_average_s=max(1, (spec["min_s"]-fixed)/missing),
                                 max_average_s=(spec["max_s"]-fixed)/missing))
    if not states:
        issues.append(dict(code="CAMPAIGN_BLOCKED", detail="Aucun parcours principal complet"))
    if pending:
        issues.append(dict(code="UNBUDGETED", detail=f"{pending} parcours sans durée entièrement renseignée"))
    if shortest and shortest["s"] < spec["min_s"]:
        issues.append(dict(code="CAMPAIGN_SHORT", detail=f"Il manque {spec['min_s']-shortest['s']} s sur la branche courte"))
    if (longest and longest["s"] > spec["max_s"]) or any(g["max_average_s"] < 1 for g in gaps):
        issues.append(dict(code="CAMPAIGN_LONG", detail="Une branche dépasse la durée maximale de la campagne"))
    return finish(spec["name"], issues, chapters=len(chapters), complete=complete, pending=pending,
                  shortest=shortest, longest=longest, trap=trap, unused=unused, gaps=gaps,
                  side=len(extra), side_known_s=sum(v for v in extra.values() if v is not None),
                  side_unknown=sum(v is None for v in extra.values()))


def render(r):
    text = (f"{r['chapters']} chapitres • {r['complete']} parcours chiffrés • {r['pending']} à compléter • "
            f"{r['side']} annexes hors du calcul")
    if r["shortest"]:
        text += f"\nDurée principale connue • {r['shortest']['s']} à {r['longest']['s']} s"
    if r["gaps"]:
        g = r["gaps"][0]
        if g["max_average_s"] >= g["min_average_s"]:
            text += (f"\nPremier parcours incomplet • {g['missing']} durées à estimer • "
                     f"moyenne nécessaire de {g['min_average_s']:.1f} à {g['max_average_s']:.1f} s")
    return text


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
