"""Vérifier un tour à partir des passages réels entre relevés de position."""

from collections import Counter
from fractions import Fraction
from math import fsum, sqrt

from audit import check, fields, named
from design_cli import finish, integer, run


def vector(row, n, key):
    check(isinstance(row, list) and len(row) == n, f"{key} • liste de {n} entiers attendue")
    for x in row:
        integer(x, key, -1_000_000_000)


def validate(plan):
    fields(plan, "name unit max_sample_ms max_speed gates samples", "", "Tour")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    integer(plan["max_sample_ms"], "max_sample_ms", 1)
    integer(plan["max_speed"], "max_speed", 1)
    gates, samples = plan["gates"], plan["samples"]
    check(isinstance(gates, list) and 2 <= len(gates) <= 128, "De 2 à 128 portes")
    check(isinstance(samples, list) and 2 <= len(samples) <= 50_000, "De 2 à 50 000 relevés")
    check(len(gates)*len(samples) <= 2_000_000, "Deux millions de couples porte et relevé au maximum")
    ids = set()
    for gate in gates:
        fields(gate, "id a b min_leg", "z_range", "Porte")
        key = gate["id"]
        check(named(key) and key not in ids, "Identifiant de porte vide ou répété")
        ids.add(key)
        vector(gate["a"], 2, key)
        vector(gate["b"], 2, key)
        check(gate["a"] != gate["b"], f"{key} • porte de largeur nulle")
        if "z_range" in gate:
            vector(gate["z_range"], 2, key)
            check(gate["z_range"][0] < gate["z_range"][1], f"{key} • hauteur incohérente")
        integer(gate["min_leg"], key)
    last = -1
    for row in samples:
        vector(row, 4, "Relevé [ms, x, y, z]")
        check(row[0] > last, "Temps positifs ou nuls et strictement croissants")
        last = row[0]


def clip(p, q, bounds):
    """Première intersection d'un déplacement dans le plan avec la porte finie."""
    low, high = 0, 1
    for axis, a, b in bounds:
        delta = q[axis] - p[axis]
        if not delta:
            if not a <= p[axis] <= b:
                return None
            continue
        x, y = sorted((Fraction(a-p[axis], delta), Fraction(b-p[axis], delta)))
        low, high = max(low, x), min(high, y)
        if low > high:
            return None
    return low


def contacts(gate, samples):
    ax, ay = gate["a"]
    bx, by = gate["b"]
    # Du côté négatif au côté positif, par exemple vers +x si la porte pointe vers +y.
    sides = [(x-ax)*(by-ay) - (y-ay)*(bx-ax) for _, x, y, _ in samples]
    axis = 1 if abs(bx-ax) >= abs(by-ay) else 2
    bounds = [(axis, *sorted((gate["a"][axis-1], gate["b"][axis-1])))]
    if "z_range" in gate:
        bounds.append((3, *gate["z_range"]))

    def event(i, u, direction):
        p, q = samples[i], samples[i+1]
        at = p[0] + u*(q[0]-p[0])
        return (at, gate["id"], direction, i, u)

    def crossing(i, u, before, after):
        p, q = samples[i], samples[i+1]
        edge = False
        for k, a, b in bounds:
            value = p[k] + u*(q[k]-p[k])
            if not a <= value <= b:
                return
            edge |= value in (a, b)
        if edge or not before or not after:
            yield event(i, u, "ambiguous")
        elif before*after < 0:
            yield event(i, u, "forward" if before < 0 else "reverse")

    i, n = 0, len(samples)
    while i < n:
        if sides[i]:
            if i+1 < n and sides[i]*sides[i+1] < 0:
                u = Fraction(sides[i], sides[i]-sides[i+1])
                yield from crossing(i, u, sides[i], sides[i+1])
        else:
            # Traiter ensemble les relevés situés sur le plan, sans double comptage.
            j = i
            while j+1 < n and sides[j+1] == 0:
                j += 1
            if j == i:
                before = sides[i-1] if i else 0
                after = sides[i+1] if i+1 < n else 0
                yield from crossing(i-1 if i else 0, 1 if i else 0, before, after)
            else:
                for k in range(i, j):
                    u = clip(samples[k], samples[k+1], bounds)
                    if u is not None:
                        yield event(k, u, "ambiguous")
                        break
            i = j
        i += 1


def distance(lengths, previous, current):
    i, u = previous[3:]
    j, v = current[3:]
    if i == j:
        return lengths[i]*float(v-u)
    return fsum([lengths[i]*float(1-u), *lengths[i+1:j], lengths[j]*float(v)])


def audit(plan):
    validate(plan)
    samples, gates = plan["samples"], plan["gates"]
    issues, lengths, events = [], [], []

    def flag(code, detail):
        issues.append(dict(code=code, detail=detail))

    worst_gap, worst_speed = (0, 0), (0, 0)
    for p, q in zip(samples, samples[1:]):
        dt = q[0]-p[0]
        squared = sum((x-y)**2 for x, y in zip(q[1:], p[1:]))
        lengths.append(sqrt(squared))
        worst_gap = max(worst_gap, (dt, p[0]))
        if squared*1_000_000 > (plan["max_speed"]*dt)**2:
            worst_speed = max(worst_speed, (1000*lengths[-1]/dt, p[0]))
    if worst_gap[0] > plan["max_sample_ms"]:
        flag("SAMPLE_GAP", f"À {worst_gap[1]} ms • {worst_gap[0]} ms sans relevé")
    if worst_speed[0]:
        flag("SPEED", f"À {worst_speed[1]} ms • {worst_speed[0]:.3f} {plan['unit']}/s")
    for gate in gates:
        for hit in contacts(gate, samples):
            check(len(events) < 20_000, "20 000 contacts au maximum")
            events.append(hit)
    events.sort()
    simultaneous = Counter(e[0] for e in events)
    crossings, forward = [], []
    for e in events:
        at, key, direction, i, u = e
        if simultaneous[at] > 1:
            direction = "ambiguous"
        if direction == "forward":
            forward.append(e)
        else:
            code = "REVERSE" if direction == "reverse" else "AMBIGUOUS"
            flag(code, f"{key} • contact à {float(at):.3f} ms")
        crossings.append(dict(gate=key, at_ms=float(at), direction=direction,
                              segment=i, fraction=float(u)))

    expected = [g["id"] for g in gates] + [gates[0]["id"]]
    observed = [e[1] for e in forward]
    legs = []
    if observed != expected:
        for e, wanted in zip(forward, expected):
            if e[1] != wanted:
                flag("ORDER", f"À {float(e[0]):.3f} ms • {e[1]} au lieu de {wanted}")
                break
        else:
            if len(observed) < len(expected):
                flag("INCOMPLETE", f"Passage manquant • {expected[len(observed)]}")
            else:
                flag("ORDER", f"Passage supplémentaire • {observed[len(expected)]}")
    else:
        for a, b, gate in zip(forward, forward[1:], gates[1:]+gates[:1]):
            length = distance(lengths, a, b)
            legs.append(dict(start=a[1], end=b[1], distance=length,
                             duration_ms=float(b[0]-a[0]), min_leg=gate["min_leg"]))
            if length + 1e-8 < gate["min_leg"]:
                flag("SHORTCUT", f"{a[1]} vers {b[1]} • {length:.3f} {plan['unit']} "
                     f"pour {gate['min_leg']} attendus")
    lap_ms = None if issues else float(forward[-1][0]-forward[0][0])
    return finish(plan["name"], issues, expected=expected, observed=observed, crossings=crossings,
                  legs=legs, unit=plan["unit"], lap_ms=lap_ms)


def render(r):
    result = "Tour à revoir" if r["lap_ms"] is None else f"Tour de {r['lap_ms']:.3f} ms"
    return f"{result} • {len(r['observed'])} passages dans le bon sens sur {len(r['expected'])} attendus"


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
