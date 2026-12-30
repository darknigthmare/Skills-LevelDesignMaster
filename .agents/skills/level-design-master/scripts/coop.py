"""Trouver une affectation et un horaire pour une suite de mécanismes coopératifs."""

from collections import Counter, defaultdict
from heapq import heappop, heappush
from itertools import permutations

from audit import check, fields, named
from design_cli import finish, integer, run


def window(value):
    check(isinstance(value, list) and len(value) == 2 and
          integer(value[0], "ouverture") <= integer(value[1], "fermeture"), "Créneau invalide")
    return value


def validate(plan):
    fields(plan, "name actors sites links stages", "max_states", "Coopération")
    check(named(plan["name"]), "Nom requis")
    integer(plan.get("max_states", 100000), "max_states", 1, 200000)
    sites, actors, stages = plan["sites"], plan["actors"], plan["stages"]
    check(isinstance(sites, list) and 1 <= len(sites) <= 128 and all(map(named, sites)) and
          len(sites) == len(set(sites)), "De 1 à 128 sites distincts")
    check(isinstance(actors, dict) and 1 <= len(actors) <= 6 and all(map(named, actors)), "De 1 à 6 partenaires")
    for actor, data in actors.items():
        fields(data, "start roles speed_m_s", "ready_ms", actor)
        check(data["start"] in sites and isinstance(data["roles"], list) and
              all(map(named, data["roles"])) and len(set(data["roles"])) == len(data["roles"]),
              "Poste de départ ou rôles invalides")
        integer(data["speed_m_s"], "speed_m_s", 1)
        integer(data.get("ready_ms", 0), "ready_ms")
    check(isinstance(stages, list) and 1 <= len(stages) <= 40, "De 1 à 40 étapes")
    step_ids = set()
    for stage in stages:
        fields(stage, "id window_ms sync_ms hold_ms posts", "", "Étape")
        check(named(stage["id"]) and stage["id"] not in step_ids, "Étape vide ou répétée")
        step_ids.add(stage["id"])
        window(stage["window_ms"])
        integer(stage["sync_ms"], "sync_ms")
        integer(stage["hold_ms"], "hold_ms", 1)
        posts = stage["posts"]
        check(isinstance(posts, list) and 1 <= len(posts) <= 12, "De 1 à 12 postes")
        for post in posts:
            fields(post, "site role", "press_ms setup_ms max_hold_ms", "Poste")
            check(post["site"] in sites and named(post["role"]), "Rôle ou site invalide")
            if "press_ms" in post:
                window(post["press_ms"])
            integer(post.get("setup_ms", 0), "setup_ms")
            if "max_hold_ms" in post:
                integer(post["max_hold_ms"], "max_hold_ms", 1)
    check(isinstance(plan["links"], list) and len(plan["links"]) <= 512, "Liaisons invalides")
    for link in plan["links"]:
        fields(link, "from to distance_m", "both role after delay_ms", "Passage")
        check(link["from"] in sites and link["to"] in sites and link["from"] != link["to"] and
              type(link.get("both", False)) is bool and named(link.get("role", "-")), "Passage invalide")
        check("after" not in link or named(link["after"]) and link["after"] in step_ids,
              "Étape de déverrouillage inconnue")
        integer(link["distance_m"], "distance_m", 1)
        integer(link.get("delay_ms", 0), "delay_ms")


def distances(plan, actor, start, opened):
    """Plus courts temps pour un équipier à la sortie d’une étape complète."""
    graph = defaultdict(list)
    speed = actor["speed_m_s"]
    for link in plan["links"]:
        if ("after" in link and link["after"] not in opened or
                "role" in link and link["role"] not in actor["roles"]):
            continue
        a, b = link["from"], link["to"]
        ms = (1000*link["distance_m"]+speed-1)//speed + link.get("delay_ms", 0)
        graph[a].append((b, ms))
        if link.get("both"):
            graph[b].append((a, ms))
    heap = [(0, start)]
    table = {start: (0, [start])}
    while heap:
        cost, here = heappop(heap)
        if table[here][0] != cost:
            continue
        for to, ms in graph[here]:
            if to not in table or cost+ms < table[to][0]:
                table[to] = (cost+ms, table[here][1]+[to])
                heappush(heap, (cost+ms, to))
    return table


def schedule(stage, arrivals):
    """Calcul exact en millisecondes, pour une affectation des postes déjà fixée."""
    opening, closing = stage["window_ms"]
    sync, hold = stage["sync_ms"], stage["hold_ms"]
    windows = []
    for post, ready in zip(stage["posts"], arrivals):
        left, right = post.get("press_ms", [opening, closing])
        low, high = max(opening, left, ready), min(closing, right)
        setup = post.get("setup_ms", 0)
        spare = post.get("max_hold_ms", closing-opening)-hold
        if low > high:
            return None, "arrival"
        if spare < 0:
            return None, "hold"
        windows.append((low, high, setup, spare))
    # Tous les appuis sont à moins de sync du plus tardif. Le poste le plus
    # lent impose donc aussi sa préparation à partir de ce dernier moins sync.
    start = max(max(lo+d for lo, _, d, _ in windows),
                max(v[0] for v in windows) + max(v[2] for v in windows) - sync)
    if start+hold > closing:
        return None, "deadline"
    # Après cette borne, les minima d'appui se déplacent aussi vite que les
    # maxima, ou restent séparés par des bornes fixes. Un échec est définitif.
    lows = [max(lo, start-d-spare) for lo, _, d, spare in windows]
    highs = [min(hi, start-d) for _, hi, d, _ in windows]
    presses = [max(lo, max(lows)-sync) for lo in lows]
    if any(press > hi for press, hi in zip(presses, highs)):
        return None, "sync"
    return (start, start+hold, presses), None


def audit(plan):
    validate(plan)
    actors, stages = plan["actors"], plan["stages"]
    names = tuple(actors)
    frontier = {tuple(a["start"] for a in actors.values()): (0, [])}
    opened, tested, summaries = set(), 0, []
    cap = plan.get("max_states", 100000)
    reasons = {"team": "Davantage de postes que de partenaires disponibles",
               "role": "Les rôles ne couvrent pas les postes simultanés",
               "path": "Aucun accès compatible après les étapes précédentes",
               "arrival": "Les partenaires arrivent après la fenêtre d’appui",
               "hold": "Maintien simultané trop long pour les postes",
               "deadline": "Maintien impossible avant la fermeture",
               "sync": "Décalage d’appui et durée de maintien incompatibles"}

    def report(complete, blocked, solution, issues):
        return finish(plan["name"], issues, complete=complete, states=tested, blocked_at=blocked,
                      possible=bool(solution) if complete else None, solution=solution, progress=summaries)

    for stage in stages:
        ident, posts = stage["id"], stage["posts"]
        rejected, updated, cache = Counter(), {}, {}
        if len(posts) > len(actors):
            rejected["team"] += 1
        else:
            for positions, (elapsed, history) in frontier.items():
                for order in permutations(range(len(actors)), len(posts)):
                    if tested >= cap:
                        return report(False, None, None, [dict(code="SEARCH_LIMIT",
                                      detail=f"{ident} • recherche interrompue après {tested} affectations")])
                    tested += 1
                    if any(p["role"] not in actors[names[i]]["roles"] for i, p in zip(order, posts)):
                        rejected["role"] += 1
                        continue
                    target, rows = list(positions), []
                    for i, post in zip(order, posts):
                        dest, name = post["site"], names[i]
                        key = (i, positions[i])
                        if key not in cache:
                            cache[key] = distances(plan, actors[name], positions[i], opened)
                        if dest not in cache[key]:
                            break
                        duration, path = cache[key][dest]
                        start = max(elapsed, actors[name].get("ready_ms", 0))
                        rows.append(dict(actor=name, site=dest, role=post["role"], path=path,
                                         departure_ms=start, arrival_ms=start+duration))
                        target[i] = dest
                    if len(rows) < len(posts):
                        rejected["path"] += 1
                        continue
                    timing, reason = schedule(stage, [r["arrival_ms"] for r in rows])
                    if reason:
                        rejected[reason] += 1
                        continue
                    start, end, presses = timing
                    # À positions identiques, attendre depuis la première fin
                    # permet de reproduire tout horaire postérieur.
                    state = tuple(target)
                    if state in updated and updated[state][0] <= end:
                        continue
                    for row, press, post in zip(rows, presses, posts):
                        row.update(press_ms=press, active_ms=press+post.get("setup_ms", 0))
                    event = dict(id=ident, start_ms=start, end_ms=end,
                                 skew_ms=max(presses)-min(presses), assignments=rows)
                    updated[state] = (end, history+[event])
        summaries.append(dict(id=ident, positions=len(updated), rejected=dict(rejected)))
        if not updated:
            explanation = " • ".join(f"{msg} ({rejected[key]})" for key, msg in reasons.items() if rejected[key])
            return report(True, ident, None, [dict(code="COOP_BLOCK", detail=f"{ident} • {explanation}")])
        frontier = updated
        opened.add(ident)
    finish_at, history = min(frontier.values(), key=lambda item: item[0])
    return report(True, None, dict(finish_ms=finish_at, stages=history), [])


def render(r):
    if not r["complete"]:
        return f"Recherche incomplète • {r['states']} affectations"
    if not r["solution"]:
        return f"Blocage • {r['blocked_at']}"
    lines = [f"Fin au plus tôt à {r['solution']['finish_ms']} ms"]
    for stage in r["solution"]["stages"]:
        lines.append(f"{stage['id']} • maintien de {stage['start_ms']} à {stage['end_ms']} ms")
        for row in stage["assignments"]:
            lines.append(f"  {row['actor']} vers {row['site']} • arrivée {row['arrival_ms']} ms • "
                         f"appui {row['press_ms']} ms")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
