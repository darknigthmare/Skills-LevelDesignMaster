"""Rejouer les raccourcis avec modes, aptitudes, charges et attentes distinctes."""

from collections import defaultdict
from heapq import heappop, heappush
from itertools import count

from audit import check, fields, named
from design_cli import finish, integer, run


MAX_WORK = 500_000


def names(items, label, maximum, minimum=0, allowed=None):
    check(isinstance(items, list) and minimum <= len(items) <= maximum and
          all(named(x) and (allowed is None or x in allowed) for x in items)
          and len(set(items)) == len(items), "Liste invalide, inconnue ou répétée • "+label)
    return items


def prepare(spec):
    fields(spec, "name nodes modes start exit actions announced min_ms max_saved_pct",
           "flags capacity required max_states probes", "Mobilité")
    check(named(spec["name"]), "Nom requis")
    nodes = names(spec["nodes"], "nodes", 256, 2)
    modes = names(spec["modes"], "modes", 16, 1)
    flags = names(spec.get("flags", []), "flags", 32)
    capacity = integer(spec.get("capacity", 0), "capacity", 0, 64)
    integer(spec.get("max_states", 50000), "max_states", 1, 50000)
    integer(spec["min_ms"], "min_ms")
    integer(spec["max_saved_pct"], "max_saved_pct", 0, 100)
    start, end = spec["start"], spec["exit"]
    fields(start, "node mode", "has charge", "Départ")
    check(start["node"] in nodes and end in nodes and start["node"] != end
          and start["mode"] in modes, "Départ, mode ou sortie invalide")
    charge = integer(start.get("charge", 0), "charge", 0, capacity)
    bits = {k: 1 << i for i, k in enumerate(flags)}

    def mask(values, label):
        return sum(bits[k] for k in names(values, label, len(flags), allowed=bits))

    initial = (start["node"], start["mode"], mask(start.get("has", []), "has"), charge)
    required = mask(spec.get("required", []), "required")
    actions = spec["actions"]
    check(isinstance(actions, dict) and 1 <= len(actions) <= 512 and all(map(named, actions)),
          "De 1 à 512 actions nommées")
    codes = {}
    outgoing = defaultdict(list)
    for key in sorted(actions):
        a = actions[key]
        fields(a, "from to mode time_ms", "switch needs grants spend refill wait_ms", key)
        check(a["from"] in nodes and a["from"] != end and a["to"] in nodes, "Lieux invalides • "+key)
        check(a["mode"] in modes and a.get("switch", a["mode"]) in modes, "Mode inconnu • "+key)
        integer(a["time_ms"], key+".time_ms")
        integer(a.get("wait_ms", 0), key+".wait_ms")
        check(not ("spend" in a and "refill" in a), "Dépense et recharge à séparer • "+key)
        for k in ("spend", "refill"):
            if k in a:
                integer(a[k], key+"."+k, 1, capacity)
        need = mask(a.get("needs", []), key+".needs")
        grant = mask(a.get("grants", []), key+".grants")
        codes[key] = (need, grant)
        outgoing[a["from"], a["mode"]].append(key)
    route = spec["announced"]
    check(isinstance(route, list) and 1 <= len(route) <= 4096
          and all(named(k) and k in actions for k in route), "Parcours annoncé inconnu ou vide")
    names(spec.get("probes", []), "probes", 3, allowed=actions)
    return initial, required, bits, codes, outgoing


def audit(spec):
    initial, required, bits, codes, outgoing = prepare(spec)
    actions, end = spec["actions"], spec["exit"]
    capacity, limit = spec.get("capacity", 0), spec.get("max_states", 50000)
    issues, searches = [], []

    def report(code, detail):
        issues.append(dict(code="SHORTCUT_"+code, detail=detail))

    def labels(mask):
        return [k for k, bit in bits.items() if mask & bit]

    def advance(state, key):
        node, mode, held, charge = state
        a = actions[key]
        needs, grants = codes[key]
        if node != a["from"] or mode != a["mode"]:
            return None, f"départ attendu {a['from']} en mode {a['mode']}, obtenu {node} en mode {mode}"
        if needs & ~held:
            return None, "manque "+", ".join(labels(needs & ~held))
        if a.get("spend", 0) > charge:
            return None, f"{charge} charge(s) disponible(s) sur {a['spend']} requise(s)"
        charge = min(capacity, charge - a.get("spend", 0) + a.get("refill", 0))
        return (a["to"], a.get("switch", mode), held | grants, charge), None

    def replay(route, declared=False):
        state, path, steps = initial, [initial[0]], []
        active = wait = 0
        for i, key in enumerate(route, 1):
            nxt, error = advance(state, key)
            if error:
                report("PLAN", f"Étape {i} • {key} • {error}")
                return None
            a = actions[key]
            active += a["time_ms"]
            wait += a.get("wait_ms", 0)
            steps.append(dict(action=key, node=nxt[0], mode=nxt[1], charge=nxt[3],
                              acquired=labels(nxt[2] & ~state[2]), at_ms=active, elapsed_ms=active+wait))
            path.append(nxt[0])
            state = nxt
        missing = labels(required & ~state[2])
        if declared and (state[0] != end or missing):
            detail = f"Arrivée annoncée à {state[0]} • sortie attendue à {end}"
            report("PLAN", detail + (" • manque "+", ".join(missing) if missing else ""))
            return None
        return dict(actions=list(route), path=path, steps=steps, missing=missing,
                    time_ms=active, wait_ms=wait, elapsed_ms=active+wait)

    def search(wall=False, without=None):
        # Deux rangs lexicographiques. Le second départage aussi les trajets de coût nul.
        best, parent = {initial: (0, 0)}, {initial: None}
        order = count()
        queue = [(0, 0, next(order), initial)]
        good = bad = first = None
        work, complete = 0, True
        while queue and complete:
            cost, tie, _, state = heappop(queue)
            if best[state] != (cost, tie):
                continue
            if state[0] == end:
                first = first or state
                if required & ~state[2]:
                    bad = bad or state
                else:
                    good = good or state
                # Le contrôle principal cherche aussi un contournement même plus lent.
                if good and (wall or without or bad or not required):
                    break
                continue
            for key in outgoing[state[:2]]:
                if key == without:
                    continue
                if work >= MAX_WORK:
                    complete = False
                    break
                work += 1
                nxt, _ = advance(state, key)
                if nxt is None:
                    continue
                a = actions[key]
                active, wait = a["time_ms"], a.get("wait_ms", 0)
                rank = (cost+active+wait, tie+active) if wall else (cost+active, tie+wait)
                if nxt in best and best[nxt] <= rank:
                    continue
                if nxt not in best and len(best) >= limit:
                    complete = False
                    break
                best[nxt], parent[nxt] = rank, (state, key)
                heappush(queue, (*rank, next(order), nxt))
        metric = "elapsed_ms" if wall else "time_ms"
        searches.append(dict(metric=metric, without=without, complete=complete,
                             states=len(best), transitions=work))
        if not complete:
            context = " sans "+without if without else ""
            report("LIMIT", f"Recherche {metric}{context} incomplète • {len(best)} états et {work} essais")

        def trace(goal):
            if goal is None:
                return None
            route = []
            while parent[goal] is not None:
                goal, key = parent[goal]
                route.append(key)
            return replay(route[::-1])

        compliant, bypass = trace(good), trace(bad)
        return (compliant if first == good else bypass), compliant, bypass

    announced = replay(spec["announced"], declared=True)
    fastest, compliant, bypass = search()
    proven = searches[0]["complete"]
    if proven and not compliant:
        report("BLOCKED", "Sortie inaccessible" if not fastest else "Aucune sortie avec tous les objectifs")
    if bypass:
        report("BYPASS", f"Sortie en {bypass['time_ms']} ms sans "+", ".join(bypass["missing"])
               +" • "+" → ".join(bypass["actions"][:12]))
    if fastest and fastest["time_ms"] < spec["min_ms"]:
        report("SHORT", f"{fastest['time_ms']} ms de jeu sur {spec['min_ms']} visées"
               +f" • {fastest['wait_ms']} ms passives")
    saved = pct = None
    skipped, added = [], []
    if announced and fastest:
        base = announced["time_ms"]
        saved = base - fastest["time_ms"]
        pct = 100 * saved / base if base else None
        visited = set(fastest["path"])
        skipped = [k for k in dict.fromkeys(announced["path"]) if k not in visited]
        planned = set(announced["actions"])
        added = [k for k in dict.fromkeys(fastest["actions"]) if k not in planned]
        if 100 * saved > base * spec["max_saved_pct"]:
            report("DROP", f"{saved} ms actives évitées sur {base} ({pct:.2f} %)"
                   +f" • maximum {spec['max_saved_pct']} % • "+ " → ".join((added or fastest["actions"])[:12]))

    quickest = compliant
    if compliant and any(a.get("wait_ms") for a in actions.values()):
        _, quickest, _ = search(wall=True)
    probes = {}
    if fastest:
        for key in spec.get("probes", []):
            alternate, valid, _ = search(without=key)
            probes[key] = dict(complete=searches[-1]["complete"],
                               extra_ms=alternate["time_ms"]-fastest["time_ms"] if alternate else None,
                               fastest_ms=alternate["time_ms"] if alternate else None,
                               compliant_ms=valid["time_ms"] if valid else None,
                               actions=alternate["actions"] if alternate else None)
    return finish(spec["name"], issues, announced=announced, fastest=fastest, compliant=compliant,
                  bypass=bypass, quickest=quickest, saved_ms=saved, saved_pct=pct,
                  skipped=skipped, added=added, probes=probes, searches=searches,
                  complete=all(s["complete"] for s in searches),
                  states=sum(s["states"] for s in searches),
                  transitions=sum(s["transitions"] for s in searches))


def render(r):
    lines = []
    for key, title in (("announced", "Annonce"), ("fastest", "Minimum actif"),
                       ("compliant", "Avec objectifs"), ("quickest", "Arrivée au plus tôt avec objectifs"),
                       ("bypass", "Contournement")):
        route = r[key]
        if route:
            lines.append(f"{title} • {route['time_ms']/1000:g} s actives, "
                         f"{route['elapsed_ms']/1000:g} s écoulées • " + " → ".join(route["actions"]))
    if r["saved_ms"] is not None:
        pct = "" if r["saved_pct"] is None else f" ({r['saved_pct']:.2f} %)"
        lines.append(f"Gain • {r['saved_ms']/1000:g} s de jeu{pct}")
    if r["skipped"]:
        lines.append("Lieux évités • " + ", ".join(r["skipped"]))
    for key, probe in r["probes"].items():
        value = "sortie inaccessible" if probe["complete"] else "recherche incomplète"
        if probe["extra_ms"] is not None:
            value = f"+{probe['extra_ms']/1000:g} s de jeu"
        lines.append(f"Sans {key} • {value}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
