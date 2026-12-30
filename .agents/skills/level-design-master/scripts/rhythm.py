"""Vérifier des commandes d'arcade horodatées et calculer un doigté par profil."""

from itertools import groupby, permutations

from audit import check, fields, named
from design_cli import finish, integer, run

MAX_WORK = 1200000


def validate(plan):
    fields(plan, "name early_ms late_ms profiles events", "", "Commandes")
    check(named(plan["name"]), "Nom requis")
    for key in ("early_ms", "late_ms"):
        integer(plan[key], key, 0, 10000)
    profiles = plan["profiles"]
    check(isinstance(profiles, dict) and 1 <= len(profiles) <= 16 and all(map(named, profiles)),
          "De 1 à 16 profils nommés")
    for name, profile in profiles.items():
        fields(profile, "reaction_ms display_ms input_ms jitter_ms hands", "", name)
        for key in ("reaction_ms", "display_ms", "input_ms", "jitter_ms"):
            integer(profile[key], key, 0, 10000)
        hands = profile["hands"]
        check(isinstance(hands, dict) and hands and hands.keys() <= {"left", "right"}, "Mains invalides")
        for key, hand in hands.items():
            fields(hand, "buttons reset_ms step_ms", "", key)
            buttons = hand["buttons"]
            check(isinstance(buttons, list) and 1 <= len(buttons) <= 32 and
                  all(map(named, buttons)) and len(buttons) == len(set(buttons)), "Boutons invalides")
            for t in ("reset_ms", "step_ms"):
                integer(hand[t], t, 0, 10000)
    events = plan["events"]
    check(isinstance(events, list) and 1 <= len(events) <= 512, "De 1 à 512 commandes")
    ids, last = set(), 0
    for event in events:
        fields(event, "id button at_ms cue_ms", "hold_ms hand", "Commande")
        name, button = event["id"], event["button"]
        check(named(name) and name not in ids and named(button), "Commande vide ou en double")
        ids.add(name)
        at = integer(event["at_ms"], name)
        check(at >= last and integer(event["cue_ms"], name) <= at,
              f"Ordre ou signal invalide • {name}")
        last = at
        integer(event.get("hold_ms", 0), name)
        check("hand" not in event or event["hand"] in ("left", "right"), f"Main invalide • {name}")
    return [list(group) for _, group in groupby(events, lambda e: e["at_ms"])]


def replay(trace, delay):
    result = []
    while trace:
        trace, at, actions = trace
        result.append([dict(id=e["id"], button=e["button"], hand=hand, at_ms=at,
                            release_ms=at+e.get("hold_ms", 0), received_ms=at+delay,
                            target_ms=e["at_ms"]) for hand, e in actions.items()])
    return [a for group in reversed(result) for a in group]


def search(plan, groups, profile, extra, work):
    hands = profile["hands"]
    order = sorted(hands)
    positions = {key: {c: i for i, c in enumerate(h["buttons"])} for key, h in hands.items()}
    delay = profile["input_ms"]
    jitter = profile["jitter_ms"] + extra
    reaction = profile["display_ms"] + profile["reaction_ms"]
    # État complet après l'accord précédent. Les heures physiques sont entières.
    states = {(-1, tuple((None, 0) for _ in order)): None}
    for group in groups:
        target = group[0]["at_ms"]
        buttons = {e["button"] for e in group}

        def blocked(code, message):
            return dict(possible=False, blocked_at=group[0]["id"], code=code, reasons=[message],
                        assignments=replay(next(iter(states.values())), delay), margin_ms=None)

        if len(buttons) != len(group) or len(group) > len(order):
            return blocked("RHYTHM_CHORD", "Bouton répété ou mains insuffisantes pour cet accord")
        options = [dict(zip(p, group)) for p in permutations(order, len(group))
                   if all(e["button"] in positions[h] and e.get("hand", h) == h for h, e in zip(p, group))]
        if not options:
            return blocked("RHYTHM_SIDE", "Aucune répartition compatible avec les boutons et côtés imposés")
        low = target - plan["early_ms"] + jitter - delay
        high = target + plan["late_ms"] - jitter - delay
        if low > high:
            return blocked("RHYTHM_MARGIN", "Variation d’entrée supérieure à la fenêtre admise")
        low = max(low, max(e["cue_ms"] for e in group) + reaction)
        if low > high:
            return blocked("RHYTHM_CUE", f"Signal à avancer d’au moins {low-high} ms pour cet accord isolé")
        next_states, earliest = {}, None
        for (prev, held), trace in states.items():
            for assign in options:
                work[0] += 1
                check(work[0] <= MAX_WORK, "Trop de transitions. Séparer la séquence après un repos complet.")
                start = max(low, prev+1)
                for side, (button, release) in zip(order, held):
                    if button is None:
                        continue
                    if button in buttons:
                        # Même en changeant de main, un bouton maintenu ne peut être repris avant son relâchement.
                        start = max(start, release+1)
                    if side in assign:
                        hand = hands[side]
                        movement = abs(positions[side][button] - positions[side][assign[side]["button"]])
                        start = max(start, release + hand["reset_ms"] + movement*hand["step_ms"])
                earliest = start if earliest is None else min(earliest, start)
                if start > high:
                    continue
                new = tuple((assign[h]["button"], start+assign[h].get("hold_ms", 0)) if h in assign else old
                            for h, old in zip(order, held))
                next_states.setdefault((start, new), (trace, start, assign))
                check(len(next_states) <= 25000, "Trop de configurations. Vérifier la séquence par sections.")
        if not next_states:
            return blocked("RHYTHM_BUSY", f"Maintien ou déplacement • retard minimal de {earliest-high} ms")
        states = next_states
    return dict(possible=True, blocked_at=None, code=None, reasons=[], margin_ms=extra,
                assignments=replay(states[min(states, key=lambda x: x[0])], delay))


def audit(plan):
    groups = validate(plan)
    profiles, issues, work = {}, [], [0]
    for name, profile in plan["profiles"].items():
        result = search(plan, groups, profile, 0, work)
        if result["possible"]:
            # La faisabilité décroît quand l'erreur résiduelle augmente.
            lo, hi = 0, (plan["early_ms"] + plan["late_ms"])//2 - profile["jitter_ms"]
            while lo < hi:
                extra = (lo + hi + 1)//2
                attempt = search(plan, groups, profile, extra, work)
                if attempt["possible"]:
                    lo, result = extra, attempt
                else:
                    hi = extra - 1
        else:
            issues.append(dict(code=result["code"], detail=f"{name} • {result['blocked_at']} • {result['reasons'][0]}"))
        profiles[name] = result
    return finish(plan["name"], issues, profiles=profiles, events=len(plan["events"]), groups=len(groups))


def render(r):
    lines = []
    for name, report in r["profiles"].items():
        if not report["possible"]:
            lines.append(f"{name} • premier blocage à {report['blocked_at']}")
            continue
        lines.append(f"{name} • {len(report['assignments'])} commandes • marge supplémentaire ±{report['margin_ms']} ms")
        for e in report["assignments"]:
            side = "gauche" if e["hand"] == "left" else "droite"
            lines.append(f"{e['id']} • {e['button']} à {e['at_ms']} ms • main {side} jusqu’à {e['release_ms']} ms")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
