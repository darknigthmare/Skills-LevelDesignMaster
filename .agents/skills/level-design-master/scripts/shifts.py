"""Explorer les configurations d'un lieu, les atterrissages et les retours après basculement."""

from collections import defaultdict, deque
from heapq import heappop, heappush
from itertools import count
from math import dist

from audit import check, fields, named, number
from design_cli import finish, integer, run


def flags(values):
    check(isinstance(values, list) and all(map(named, values)) and len(set(values)) == len(values),
          "Liste de pouvoirs ou interrupteurs invalide")
    return frozenset(values)


def guard(item):
    need, avoid = flags(item.get("needs", [])), flags(item.get("without", []))
    check(not need & avoid, "Condition à la fois exigée et interdite")
    return need, avoid


def allowed(rule, inventory):
    need, avoid = rule
    return need <= inventory and avoid.isdisjoint(inventory)


def prepare(plan):
    fields(plan, "name unit dimensions body_height start exit worlds shifts required",
           "initial max_states min_ms", "Basculements")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    dim = integer(plan["dimensions"], "dimensions", 2, 3)
    number(plan["body_height"], "body_height", True)
    integer(plan.get("max_states", 20000), "max_states", 1, 20000)
    integer(plan.get("min_ms", 0), "min_ms")
    worlds = plan["worlds"]
    check(isinstance(worlds, dict) and 2 <= len(worlds) <= 16 and all(map(named, worlds)),
          "De 2 à 16 configurations nommées")
    known = set(flags(plan.get("initial", [])))
    demand = set(flags(plan["required"]))
    sites, arcs = {}, defaultdict(list)
    permanent, reversible = set(), set()
    for world, src in worlds.items():
        fields(src, "sites links", "", world)
        raw = src["sites"]
        check(isinstance(raw, dict) and 1 <= len(raw) <= 256 and all(map(named, raw)), "Lieux invalides")
        for key, p in raw.items():
            fields(p, "at floor headroom", "needs without grant toggle", key)
            check(isinstance(p["at"], list) and len(p["at"]) == dim and
                  all(type(x) in (float, int) and abs(x) <= 1e9 for x in p["at"]),
                  f"Position incohérente • {key}")
            check(type(p["floor"]) is bool, "Sol booléen requis")
            number(p["headroom"], "headroom")
            rule, grant, switches = guard(p), flags(p.get("grant", [])), p.get("toggle", {})
            check(isinstance(switches, dict) and all(map(named, switches)), "Interrupteurs invalides")
            for key2, delay in switches.items():
                integer(delay, key2, 1)
            known.update(grant, switches)
            permanent.update(grant)
            reversible.update(switches)
            demand.update(*rule)
            sites[world, key] = (p, rule, grant)
        links = src["links"]
        check(isinstance(links, list) and len(links) <= 1024, "Liaisons invalides")
        for link in links:
            fields(link, "from to ms", "both needs without", "Liaison")
            a, b = link["from"], link["to"]
            check(named(a) and named(b) and a in raw and b in raw and a != b and
                  type(link.get("both", False)) is bool, f"Liaison invalide • {world}")
            rule = guard(link)
            demand.update(*rule)
            delay = integer(link["ms"], "ms", 1)
            arcs[world, a].append(((world, b), rule, delay, None))
            if link.get("both"):
                arcs[world, b].append(((world, a), rule, delay, None))
    for k in ("start", "exit"):
        point = plan[k]
        check(isinstance(point, list) and len(point) == 2 and all(map(named, point)) and
              tuple(point) in sites, f"Lieu inconnu • {k}")
    check(plan["start"] != plan["exit"], "Départ et sortie identiques")
    shifts = plan["shifts"]
    check(isinstance(shifts, dict) and 1 <= len(shifts) <= 256 and all(map(named, shifts)),
          "De 1 à 256 basculements")
    for key, shift in shifts.items():
        fields(shift, "from to ms max_drift return", "needs without", key)
        for k in ("from", "to"):
            point = shift[k]
            check(isinstance(point, list) and len(point) == 2 and all(map(named, point)) and
                  tuple(point) in sites, f"Basculement inconnu • {key}")
        check(shift["from"][0] != shift["to"][0] and type(shift["return"]) is bool,
              f"Déclarer deux configurations distinctes et un retour booléen • {key}")
        rule = guard(shift)
        demand.update(*rule)
        number(shift["max_drift"], "max_drift")
        arcs[tuple(shift["from"])].append((tuple(shift["to"]), rule, integer(shift["ms"], "ms", 1), key))
    check(demand <= known, "Pouvoir ou interrupteur inconnu • " + ", ".join(sorted(demand-known)))
    check(not permanent & reversible, "Un gain permanent ne peut pas être un interrupteur")
    check(len(known) <= 64, "Découper le niveau par séquences")
    return sites, arcs


def audit(plan):
    sites, arcs = prepare(plan)
    start, end = tuple(plan["start"]), tuple(plan["exit"])
    required = flags(plan["required"])
    initial = (start, flags(plan.get("initial", [])) | sites[start][2])
    cap = plan.get("max_states", 20000)

    def supports(site, inventory):
        p, rule, _ = sites[site]
        return p["floor"] and p["headroom"] >= plan["body_height"] and allowed(rule, inventory)

    check(supports(start, flags(plan.get("initial", []))) and supports(start, initial[1]),
          "Point de départ impraticable")
    serial, best, parent = count(), {initial: 0}, {initial: None}
    heap = [(0, next(serial), initial)]
    wins, bypasses, unsafe, returns = [], [], {}, defaultdict(list)
    reverse, by_site = defaultdict(list), defaultdict(list)
    work, done, attempts = 0, False, set()
    issues = []

    def trace(state):
        path = []
        while state is not None:
            site, inventory = state
            prev = parent[state]
            path.append(dict(world=site[0], site=site[1], flags=sorted(inventory), at_ms=best[state],
                             action=prev[1] if prev else "Départ"))
            state = prev[0] if prev else None
        return path[::-1]

    def report():
        return finish(plan["name"], issues, complete=done, states=len(best), possible=True if wins else (
                      False if done else None), solution=trace(wins[0]) if wins else None,
                      bypass=trace(bypasses[0]) if bypasses else None, trapped=trap,
                      return_example=bad_return, unsafe_shifts=list(unsafe.values()),
                      failed_returns=failures if done else None,
                      unused_shifts=sorted(plan["shifts"].keys()-attempts) if done else None)

    trap, bad_return, failures = None, None, 0

    def stop():
        issues.append(dict(code="SEARCH_LIMIT", detail="Découper les configurations et vérifier les raccords"))
        return report()

    def move(nxt, delay, label):
        if nxt not in best and len(best) >= cap:
            return False
        reverse[nxt].append(state)
        if elapsed+delay < best.get(nxt, float("inf")):
            best[nxt] = elapsed+delay
            parent[nxt] = (state, label)
            heappush(heap, (elapsed+delay, next(serial), nxt))
        return True

    while heap:
        elapsed, _, state = heappop(heap)
        if best[state] != elapsed:
            continue
        here, inventory = state
        by_site[here].append(state)
        if here == end:
            (wins if required <= inventory else bypasses).append(state)
            continue
        p = sites[here][0]
        work += len(p.get("toggle", {})) + len(arcs[here])
        if work > 300000:
            return stop()
        for key, delay in p.get("toggle", {}).items():
            updated = inventory ^ {key}
            if supports(here, updated) and not move((here, updated), delay, "Inverser " + key):
                return stop()
        for there, rule, delay, shift in arcs[here]:
            if not allowed(rule, inventory):
                continue
            if shift:
                attempts.add(shift)
            q, _, grant = sites[there]
            updated = inventory | grant
            reason = None
            if shift and dist(p["at"], q["at"]) > plan["shifts"][shift]["max_drift"] + 1e-9:
                reason = "décalage excessif"
            elif not q["floor"]:
                reason = "sol absent"
            elif q["headroom"] < plan["body_height"]:
                reason = "hauteur insuffisante"
            elif not supports(there, inventory) or not supports(there, updated):
                reason = "appui indisponible dans cet état"
            if reason:
                if shift and shift not in unsafe:
                    unsafe[shift] = dict(shift=shift, flags=sorted(inventory), reason=reason)
                    issues.append(dict(code="SHIFT_LANDING", detail=f"{shift} • {reason}"))
                continue
            nxt = (there, updated)
            if shift and plan["shifts"][shift]["return"]:
                returns[here].append((shift, state, nxt))
            if not move(nxt, delay, "Basculer • " + shift if shift else "Rejoindre " + there[1]):
                return stop()

    def reach(targets):
        nonlocal work
        back = set(targets)
        queue = deque(targets)
        while queue:
            s = queue.popleft()
            work += 1 + len(reverse[s])
            if work > 2500000:
                return None
            for pred in reverse[s]:
                if pred not in back:
                    queue.append(pred)
                    back.add(pred)
        return back

    winners = reach(wins)
    if winners is None:
        return stop()
    stuck = next((s for s in best if s[0] != end and s not in winners), None)
    if stuck and wins:
        trap = trace(stuck)
        issues.append(dict(code="SHIFT_TRAP", detail="Aucune fin conforme depuis " + " / ".join(stuck[0])))
    if not wins:
        issues.append(dict(code="SHIFT_EXIT", detail="Aucune sortie avec les prérequis attendus"))
    elif best[wins[0]] < plan.get("min_ms", 0):
        issues.append(dict(code="SHIFT_SHORT", detail=f"Fin conforme dès {best[wins[0]]} ms"))
    if bypasses:
        missing = sorted(required - bypasses[0][1])
        issues.append(dict(code="SHIFT_BYPASS", detail=f"Sortie à {best[bypasses[0]]} ms sans " + ", ".join(missing)))
    for site, tests in returns.items():
        reachable = reach(by_site[site])
        if reachable is None:
            return stop()
        for key, before, arrival in tests:
            if arrival not in reachable:
                failures += 1
                if bad_return is None:
                    bad_return = dict(shift=key, before=trace(before), after_flags=sorted(arrival[1]))
    if bad_return:
        issues.append(dict(code="SHIFT_RETURN", detail=f"{failures} retours impossibles • dont {bad_return['shift']}"))
    unused = sorted(plan["shifts"].keys()-attempts)
    if unused:
        issues.append(dict(code="SHIFT_UNUSED", detail="Basculements jamais proposés • " + ", ".join(unused)))
    done = True
    return report()


def render(r):
    lines = [f"États explorés • {r['states']}"]
    for key, label in (("solution", "Fin conforme"), ("bypass", "Contournement"), ("trapped", "Impasse")):
        path = r[key]
        if path:
            lines.append(f"{label} à {path[-1]['at_ms']} ms • " +
                         " → ".join(v["world"] + " / " + v["site"] for v in path))
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
