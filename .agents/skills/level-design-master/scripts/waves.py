"""Planifier des renforts par rôle, entrée et secteur, en incluant les groupes encore actifs."""

from collections import Counter

import encounters
from audit import check, fields, named
from design_cli import finish, integer, run


def quota(q, low=0):
    check(isinstance(q, list) and len(q) == 3 and
          all(integer(x, "Effectif", low, 64) >= low for x in q) and q[0] <= q[1] <= q[2],
          "Quotas entiers minimum, cible, plafond dans l’ordre requis")


def validate(plan):
    fields(plan, "name max_pressure max_active roles zones entries waves", "max_states", "Vagues")
    check(named(plan["name"]), "Nom requis")
    for k in ("max_active", "max_pressure"):
        integer(plan[k], k, 1)
    integer(plan.get("max_states", 50000), "max_states", 1, 200000)
    for k, size in (("roles", 12), ("entries", 16), ("zones", 12)):
        check(isinstance(plan[k], dict) and 1 <= len(plan[k]) <= size and all(map(named, plan[k])),
              f"De 1 à {size} éléments nommés • {k}")
    for key, role in plan["roles"].items():
        fields(role, "weight duration_ms", "", key)
        integer(role["weight"], key, 1)
        integer(role["duration_ms"], key, 1)
    for key, zone in plan["zones"].items():
        fields(zone, "max_active", "max_pressure", key)
        integer(zone["max_active"], key, 1)
        integer(zone.get("max_pressure", plan["max_pressure"]), key, 1)
    for key, entry in plan["entries"].items():
        fields(entry, "zone accepts capacity", "cooldown_ms", key)
        check(named(entry["zone"]) and entry["zone"] in plan["zones"], "Zone inconnue")
        roles = entry["accepts"]
        check(isinstance(roles, list) and roles and all(named(k) and k in plan["roles"] for k in roles)
              and len(roles) == len(set(roles)), "Rôles invalides ou en double")
        integer(entry["capacity"], key, 1, 64)
        integer(entry.get("cooldown_ms", 0), key)
    check(isinstance(plan["waves"], list) and 1 <= len(plan["waves"]) <= 16, "De 1 à 16 vagues")
    seen = set()
    for w in plan["waves"]:
        fields(w, "id zone starts_ms total roles", "", "Vague")
        check(named(w["id"]) and w["id"] not in seen, "Identifiant de vague vide ou répété")
        seen.add(w["id"])
        check(named(w["zone"]) and w["zone"] in plan["zones"], "Zone inconnue")
        times = w["starts_ms"]
        check(isinstance(times, list) and 1 <= len(times) <= 16 and
              all(integer(t, "starts_ms") >= 0 for t in times) and len(times) == len(set(times)),
              "De 1 à 16 créneaux distincts par vague")
        quota(w["total"], 1)
        check(isinstance(w["roles"], dict) and w["roles"] and w["roles"].keys() <= plan["roles"].keys(),
              "Liste de rôles vide ou inconnue")
        for q in w["roles"].values():
            quota(q)


class Exhausted(Exception):
    pass


def search(plan):
    """Minimiser les écarts, puis le pic, la concentration aux entrées et les horaires."""
    limit = plan.get("max_states", 50000)
    states, best, chosen = 0, None, None
    pending, rejected = [], Counter()

    def charge():
        nonlocal states
        if states >= limit:
            raise Exhausted
        states += 1

    def allocations(count, eligible, room):
        # Toutes les partitions entières d'un effectif entre les accès encore libres.
        spare = [0] * (len(eligible)+1)
        for i in reversed(range(len(eligible))):
            spare[i] = spare[i+1] + room[eligible[i]]
        if spare[0] < count:
            rejected["entry"] += 1
            return
        split = {}

        def visit(i, left):
            charge()
            if not left:
                yield split.copy()
                return
            key = eligible[i]
            for n in range(max(0, left-spare[i+1]), min(left, room[key])+1):
                if n:
                    split[key] = n
                yield from visit(i+1, left-n)
                split.pop(key, None)

        yield from visit(0, count)

    def visit(i, score):
        nonlocal best, chosen
        charge()
        if best is not None and score >= best:
            return
        if i == len(plan["waves"]):
            best, chosen = score, pending.copy()
            return
        wave = plan["waves"][i]
        zone = plan["zones"][wave["zone"]]
        entries = {k: v for k, v in sorted(plan["entries"].items()) if v["zone"] == wave["zone"]}
        keys = sorted(wave["roles"], key=lambda k: (sum(k in e["accepts"] for e in entries.values()), k))
        low, target, high = wave["total"]
        for start in sorted(wave["starts_ms"]):
            charge()
            if pending and pending[-1]["start_ms"] > start:
                rejected["order"] += 1
                continue
            room = {k: v["capacity"] for k, v in entries.items()}
            previous = Counter()
            active = pressure = local = local_pressure = 0
            for old in pending:
                elapsed = start - old["start_ms"]
                for key, count in old["roles"].items():
                    role = plan["roles"][key]
                    if elapsed < role["duration_ms"]:
                        active += count
                        pressure += count * role["weight"]
                        if old["zone"] == wave["zone"]:
                            local += count
                            local_pressure += count * role["weight"]
                for key, roles in old["entries"].items():
                    if key not in entries:
                        continue
                    if not elapsed:
                        n = sum(roles.values())
                        room[key] -= n
                        previous[key] += n
                    elif elapsed < entries[key].get("cooldown_ms", 0):
                        room[key] = 0
            space = min(plan["max_active"]-active, zone["max_active"]-local, high)
            pressure_left = min(plan["max_pressure"]-pressure,
                                zone.get("max_pressure", plan["max_pressure"])-local_pressure)
            roles, placed = {}, {k: {} for k in entries}

            def fill(j, count, weight, penalty):
                charge()
                if best is not None and (penalty, max(score[1], pressure+weight)) > best[:2]:
                    return
                if count > space or count+sum(wave["roles"][k][0] for k in keys[j:]) > space:
                    rejected["capacity"] += 1
                    return
                if count+sum(wave["roles"][k][2] for k in keys[j:]) < low:
                    rejected["minimum"] += 1
                    return
                if j == len(keys):
                    load = {k: sum(v.values()) for k, v in placed.items()}
                    balance = sum(n*n + 2*n*previous[k] for k, n in load.items())
                    pending.append(dict(id=wave["id"], zone=wave["zone"], start_ms=start,
                                        count=count, roles=roles.copy(), active=active+count,
                                        pressure=pressure+weight,
                                        entries={k: v.copy() for k, v in placed.items() if v}))
                    visit(i+1, (penalty+abs(count-target), max(score[1], pressure+weight),
                                score[2]+balance, score[3]+start))
                    pending.pop()
                    return
                key = keys[j]
                lo, goal, hi = wave["roles"][key]
                eligible = [k for k in entries if key in entries[k]["accepts"] and room[k] > 0]
                for n in sorted(range(lo, min(hi, space-count)+1), key=lambda x: abs(x-goal)):
                    charge()
                    power = weight + n*plan["roles"][key]["weight"]
                    if power > pressure_left:
                        rejected["pressure"] += 1
                        continue
                    for split in allocations(n, eligible, room):
                        for gate, amount in split.items():
                            placed[gate][key] = amount
                            room[gate] -= amount
                        if n:
                            roles[key] = n
                        fill(j+1, count+n, power, penalty+abs(n-goal))
                        roles.pop(key, None)
                        for gate, amount in split.items():
                            del placed[gate][key]
                            room[gate] += amount

            fill(0, 0, 0, score[0])

    complete = True
    try:
        visit(0, (0, 0, 0, 0))
    except Exhausted:
        complete = False
    return chosen, best, states, complete, dict(rejected)


def audit(plan):
    validate(plan)
    schedule, score, states, complete, rejected = search(plan)
    issues, groups, windows = [], {}, []
    if not complete:
        issues.append(dict(code="SEARCH_LIMIT", detail=f"Recherche interrompue après {states} états"))
    elif not schedule:
        issues.append(dict(code="NO_WAVE_PLAN", detail="Aucune composition ne respecte les plafonds et les accès"))
    if schedule:
        for i, row in enumerate(schedule, 1):
            for key, n in row["roles"].items():
                role = plan["roles"][key]
                groups[f"{i} • {key}"] = dict(start_ms=row["start_ms"],
                                                end_ms=row["start_ms"]+role["duration_ms"],
                                                count=n, weight=role["weight"])
        windows = encounters.measure_waves(dict(waves=groups, max_pressure=plan["max_pressure"]),
                                           lambda code, detail: issues.append(dict(code=code, detail=detail)))
    return finish(plan["name"], issues, schedule=schedule, states=states, complete=complete,
                  deviation=score[0] if score else None, rejected=rejected, encounter_waves=groups,
                  peak_pressure=max((v["pressure"] for v in windows), default=None), windows=windows,
                  peak_active=max((sum(v["active"].values()) for v in windows), default=None))


def render(r):
    lines = [f"États examinés • {r['states']}"]
    if r["schedule"]:
        lines.append(f"Pics • {r['peak_active']} acteurs, pression {r['peak_pressure']} • écart {r['deviation']}")
        for w in r["schedule"]:
            gates = ", ".join(f"{key} × {sum(v.values())}" for key, v in w["entries"].items())
            lines.append(f"{w['id']} • {w['zone']} • {w['start_ms']} ms • {gates}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
