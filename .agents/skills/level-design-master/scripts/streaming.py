"""Simuler les préchargements, retours et pics de mémoire sur une traversée."""

from bisect import bisect_right
from fractions import Fraction
from math import ceil

from audit import check, fields, named
from design_cli import finish, integer, run


def interpolate(xs, ys, x):
    """Interpolation exacte entre deux points de la trace."""
    i = min(len(xs)-2, bisect_right(xs, x)-1)
    return ys[i] + Fraction((x-xs[i])*(ys[i+1]-ys[i]), xs[i+1]-xs[i])


def schedule(plan):
    fields(plan, "name route zones budget_mib rate_mib_s warmup_ms", "", "Traversée")
    check(named(plan["name"]), "Nom requis")
    rate = integer(plan["rate_mib_s"], "rate_mib_s", 1)
    integer(plan["budget_mib"], "budget_mib", 1)
    warmup = integer(plan["warmup_ms"], "warmup_ms")
    route = plan["route"]
    check(isinstance(route, list) and 2 <= len(route) <= 50_000, "De 2 à 50 000 relevés")
    meters, times = [], []
    for row in route:
        check(isinstance(row, list) and len(row) == 2, "Relevé attendu [mètres, millisecondes]")
        x, t = integer(row[0], "distance"), integer(row[1], "temps")
        check((not meters and x == t == 0) or (meters and x > meters[-1] and t > times[-1]),
              "Commencer à [0, 0] puis augmenter strictement distance et temps")
        meters.append(x)
        times.append(t)

    def at(x):
        return interpolate(meters, times, x)

    zones = plan["zones"]
    check(isinstance(zones, list) and 1 <= len(zones) <= 2000, "De 1 à 2 000 zones")
    jobs, ids, count = [], set(), 0
    for z in zones:
        fields(z, "id transfer_mib resident_mib lead_m visits", "hold_m latency_ms", "Zone")
        key = z["id"]
        check(named(key) and key not in ids, "Identifiant de zone vide ou répété")
        ids.add(key)
        size = integer(z["transfer_mib"], key, 1)
        integer(z["resident_mib"], key, 1)
        lead = integer(z["lead_m"], key)
        hold = integer(z.get("hold_m", 0), key)
        service = integer(z.get("latency_ms", 0), key) + Fraction(1000*size, rate)
        visits = z["visits"]
        check(isinstance(visits, list) and visits, f"{key} • visites manquantes")
        count += len(visits)
        check(count <= 20_000, "20 000 visites au maximum")
        previous_end, unload = -1, -1
        for pair in visits:
            check(isinstance(pair, list) and len(pair) == 2, f"{key} • [entrée, sortie] attendu")
            start = integer(pair[0], key, 0, meters[-1])
            end = integer(pair[1], key, start+1, meters[-1])
            check(start >= previous_end, f"{key} • visites en désordre ou superposées")
            previous_end = end
            request = max(0, start-lead)
            # Une seconde demande avant la libération conserve la même réservation.
            if request > unload:
                jobs.append(dict(zone=z, request_ms=at(request) if request else -warmup,
                                 first_m=start, service_ms=service, visits=[]))
            unload = min(meters[-1], end+hold)
            jobs[-1]["release_ms"] = at(unload)
            jobs[-1]["visits"].append((start, end, at(start), at(end)))
    jobs.sort(key=lambda j: (j["request_ms"], j["first_m"], j["zone"]["id"]))
    return meters, times, jobs


def memory_peak(jobs):
    events = []
    for j in jobs:
        size = j["zone"]["resident_mib"]
        events.extend(((j["request_ms"], size), (j["release_ms"], -size)))
    peak = current = 0
    for t, delta in sorted(events):  # Libérer avant de réserver au même instant.
        current += delta
        if current > peak:
            peak, when = current, t
    active = [j["zone"]["id"] for j in jobs if j["request_ms"] <= when < j["release_ms"]]
    return dict(mib=peak, at_ms=float(when), zones=active)


def audit(plan):
    meters, times, jobs = schedule(plan)
    issues, loads, visits, seen = [], [], [], set()
    peak = memory_peak(jobs)
    if peak["mib"] > plan["budget_mib"]:
        issues.append(dict(code="MEMORY", detail=f"{peak['mib']} Mio réservés à {peak['at_ms']:g} ms "
                           f"pour {plan['budget_mib']} Mio disponibles"))
    available = -plan["warmup_ms"]
    for job in jobs:
        key = job["zone"]["id"]
        request, release = job["request_ms"], job["release_ms"]
        start = max(request, available)
        finish_at = start + job["service_ms"]
        # La file annule un travail périmé sans interrompre celui qui le précède.
        available = max(available, min(release, finish_at))
        ready = finish_at if finish_at <= release else None
        wait = start - request
        first_ms = job["visits"][0][2]
        deadline = first_ms - job["service_ms"] - wait
        trigger = interpolate(times, meters, max(0, deadline))
        loads.append(dict(zone=key, reload=key in seen, request_ms=float(request),
                          start_ms=float(start) if start < release else None,
                          release_ms=float(release), ready_ms=None if ready is None else float(ready),
                          service_ms=float(job["service_ms"]), queue_ms=float(min(start, release)-request),
                          suggested_lead_m=ceil(job["first_m"]-trigger),
                          required_warmup_ms=ceil(max(0, -deadline))))
        seen.add(key)
        for begin, end, entry, exit_ in job["visits"]:
            late = min(exit_, max(entry, finish_at))-entry
            state = "missed" if finish_at >= exit_ else "late" if late else "ready"
            visits.append(dict(zone=key, start_m=begin, end_m=end, entry_ms=float(entry),
                               exit_ms=float(exit_), load_index=len(loads)-1, state=state, late_ms=float(late)))
            if late:
                code = "MISSED_ZONE" if state == "missed" else "STREAM_LATE"
                issues.append(dict(code=code, detail=f"{key} • {begin} à {end} m • "
                                   f"zone absente durant {float(late):.3f} ms"))
    visits.sort(key=lambda v: (v["start_m"], v["zone"]))
    return finish(plan["name"], issues, distance_m=meters[-1], duration_ms=times[-1],
                  peak=peak, loads=loads, visits=visits, reloads=len(loads)-len(seen))


def render(r):
    return (f"{r['distance_m']} m en {r['duration_ms']} ms • Visites {len(r['visits'])} • "
            f"Rechargements {r['reloads']}\nPic de {r['peak']['mib']} Mio à {r['peak']['at_ms']:g} ms")


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
