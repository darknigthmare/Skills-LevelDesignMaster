"""Vérifier les créneaux d’évacuation et répartir les places entre les joueurs."""

import argparse
import json
import sys
from pathlib import Path

from audit import check, fields, named, unique
from world import ms as milliseconds


def ms(value):
    n = milliseconds(value)
    check(n <= 10**12, 'Durée hors limites')
    return n


def spans(raw, name):
    check(isinstance(raw, list) and len(raw) <= 128, f"Liste de 128 interruptions maximum • {name}")
    result = []
    for period in raw:
        check(isinstance(period, list) and len(period) == 2, f"Interruption invalide • {name}")
        a, b = map(ms, period)
        check(a < b, f"Interruption vide ou inversée • {name}")
        result.append((a, b))
    return result


def validate(plan):
    fields(plan, "name players exits min_margin_s", "required min_choices", "Évacuation")
    check(named(plan["name"]), "Nom requis")
    players, exits = plan["players"], plan["exits"]
    for table in (players, exits):
        check(isinstance(table, dict) and 1 <= len(table) <= 128 and all(map(named, table)),
              "Entre 1 et 128 joueurs ou sorties nommés")
    for key, low, high in (("required", 1, len(players)), ("min_choices", 0, 128)):
        if key in plan:
            check(type(plan[key]) is int and low <= plan[key] <= high, f"Valeur invalide • {key}")
    ms(plan["min_margin_s"])
    unavailable = {}
    for site, data in exits.items():
        fields(data, "open_s close_s hold_s capacity", "interruptions", site)
        check(ms(data["open_s"]) < ms(data["close_s"]), f"Créneau vide ou inversé • {site}")
        ms(data["hold_s"])
        check(type(data["capacity"]) is int and 1 <= data["capacity"] <= 1_000_000,
              f"Nombre de places invalide • {site}")
        unavailable[site] = spans(data.get("interruptions", []), site)
    workload = 0
    for p, data in players.items():
        fields(data, "ready_s travel_s", "interruptions", p)
        ms(data["ready_s"])
        travel, stops = data["travel_s"], data.get("interruptions", {})
        check(isinstance(travel, dict) and travel.keys() <= exits.keys()
              and isinstance(stops, dict) and stops.keys() <= travel.keys(),
              f"Destination ou interruption sans trajet • {p}")
        for site, seconds in travel.items():
            ms(seconds)
            workload += 1 + len(unavailable[site]) + len(spans(stops.get(site, []), p))
            check(workload <= 200_000, "Trop de créneaux. Découper en groupes d’évacuation indépendants")
    return unavailable


def options(player, site, gate, blocked):
    """Créneaux libres avec début inclus et fin exclue. Temps internes en millisecondes."""
    travel = ms(player["travel_s"][site])
    arrival = ms(player["ready_s"]) + travel
    hold, close = ms(gate["hold_s"]), ms(gate["close_s"])
    cursor = max(ms(gate["open_s"]), arrival)
    openings = []
    personal = spans(player.get("interruptions", {}).get(site, []), site)
    for begin, end in sorted(blocked + personal) + [(close, close)]:
        if cursor >= close:
            break
        stop = min(begin, close)
        if cursor + hold < stop:
            openings.append(dict(start_s=cursor/1000, finish_s=(cursor+hold)/1000,
                                 wait_s=(cursor-arrival)/1000, hold_s=hold/1000,
                                 until_s=stop/1000, margin_s=(stop-cursor-hold)/1000))
        cursor = max(cursor, end)
    return dict(travel_s=travel/1000, arrival_s=arrival/1000, windows=openings)


def match(ranks, capacities, threshold):
    """Chemins alternants entre joueurs et sorties, sans déplier les places."""
    users = {k: [] for k in capacities}
    assignment = {}

    def add(person, seen):
        for margin, site in ranks[person]:
            if margin < threshold:
                break
            if site in seen:
                continue
            seen.add(site)
            if len(users[site]) < capacities[site]:
                users[site].append(person)
                assignment[person] = site
                return True
            for i, current in enumerate(users[site]):
                if add(current, seen):
                    users[site][i] = person
                    assignment[person] = site
                    return True
        return False

    for p in ranks:
        add(p, set())
    return assignment, users


def bottleneck(ranks, capacities, threshold, assignment, users):
    """Depuis les non affectés, isoler le groupe qui se dispute les mêmes places."""
    people, sites = set(ranks) - assignment.keys(), set()
    queue = list(people)
    while queue:
        p = queue.pop()
        for margin, site in ranks[p]:
            if margin >= threshold and site not in sites:
                sites.add(site)
                for occupant in users[site]:
                    if occupant not in people:
                        people.add(occupant)
                        queue.append(occupant)
    if not people:
        return None
    seats = sum(capacities[k] for k in sites)
    return dict(players=sorted(people), exits=sorted(sites), seats=seats, shortage=len(people)-seats)


def audit(plan):
    unavailable = validate(plan)
    players, exits = plan["players"], plan["exits"]
    capacities = {k: v["capacity"] for k, v in exits.items()}
    required = plan.get("required", len(players))
    threshold = ms(plan["min_margin_s"])
    candidate, ranks, issues = {}, {}, []
    for p, data in sorted(players.items()):
        routes = {}
        scores = []
        for site in sorted(data["travel_s"]):
            route = routes[site] = options(data, site, exits[site], unavailable[site])
            if route["windows"]:
                scores.append((max(ms(x["margin_s"]) for x in route["windows"]), site))
        ranks[p] = sorted(scores, key=lambda pair: (-pair[0], pair[1]))
        available = [k for m, k in ranks[p] if m >= threshold]
        candidate[p] = dict(routes=routes, available=available)
        if len(available) < plan.get("min_choices", 1):
            issues.append(dict(code="LOCAL_OPTIONS",
                               detail=f"{p} • {len(available)} sorties avec la marge demandée "
                                      f"sur {plan.get('min_choices', 1)} visées"))

    possible = len(match(ranks, capacities, 0)[0])
    assignment, users = match(ranks, capacities, threshold)
    count = len(assignment)
    conflict = bottleneck(ranks, capacities, threshold, assignment, users)
    if count < required:
        if possible >= required:
            code = "TIGHT_WINDOWS"
        elif sum(bool(r) for r in ranks.values()) < required:
            code = "NO_WINDOW"
        else:
            code = "SEAT_CONFLICT"
        issues.append(dict(code=code, detail=f"{count} évacuations avec marge sur {required} demandées "
                           f"• {len(conflict['players'])} joueurs pour {conflict['seats']} places accessibles"))

    # Après le nombre de départs, maximiser la plus petite marge du groupe affecté.
    thresholds = sorted({m for scores in ranks.values() for m, _ in scores if m >= threshold})
    floor = threshold
    lo, hi = 0, len(thresholds)
    while lo < hi:
        mid = (lo + hi) // 2
        trial, _ = match(ranks, capacities, thresholds[mid])
        if len(trial) == count:
            floor, assignment = thresholds[mid], trial
            lo = mid + 1
        else:
            hi = mid
    selected = {}
    for p, site in assignment.items():
        route = candidate[p]["routes"][site]
        pick = next(x for x in route["windows"] if ms(x["margin_s"]) >= floor)
        selected[p] = dict(exit=site, travel_s=route["travel_s"], arrival_s=route["arrival_s"], **pick)
    return dict(name=plan["name"], status="review" if issues else "within_model", issues=issues,
                players=candidate, required=required, possible=possible, assigned=count,
                assignment=selected, minimum_margin_s=floor/1000 if count else None,
                unassigned=sorted(players.keys() - selected.keys()), bottleneck=conflict)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(plan)
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"Entrée invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['name']} • {result['assigned']} départs avec marge "
              f"sur {result['required']} demandés • {result['possible']} sans marge minimale")
        for p, r in result["assignment"].items():
            print(f"{p} → {r['exit']} • trajet {r['travel_s']:g} s • attente {r['wait_s']:g} s "
                  f"• maintien {r['hold_s']:g} s • départ à {r['finish_s']:g} s • marge {r['margin_s']:g} s")
        for issue in result["issues"]:
            print(f"{issue['code']} • {issue['detail']}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
