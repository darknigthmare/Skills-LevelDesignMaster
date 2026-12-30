"""Calculer exactement les chances d’obtenir une main utile dans un paquet fini."""

from collections import defaultdict
from fractions import Fraction
from math import comb

from audit import check, fields, named, number
from design_cli import finish, integer, run

MAX_WORK = 500_000


def validate(plan):
    fields(plan, "name deck hand goals", "draws policy", "Ouverture")
    deck, goals = plan["deck"], plan["goals"]
    check(named(plan["name"]) and isinstance(deck, dict) and 1 <= len(deck) <= 24 and all(map(named, deck)),
          "Nom et 1 à 24 familles de cartes requis")
    for key, group in deck.items():
        fields(group, "count cost", "", key)
        integer(group["count"], key, 0, 500)
        integer(group["cost"], key)
    total = sum(g["count"] for g in deck.values())
    check(1 <= total <= 500, "Paquet de 1 à 500 cartes requis")
    integer(plan["hand"], "hand", 1, total)
    integer(plan.get("draws", 0), "draws", 0, total-plan["hand"])
    check(isinstance(goals, dict) and 1 <= len(goals) <= 24 and all(map(named, goals)), "De 1 à 24 objectifs")
    index = {k: i for i, k in enumerate(deck)}
    patterns = {}
    for key, goal in goals.items():
        fields(goal, "any_of", "min_open_pct min_pct", key)
        for k in ("min_open_pct", "min_pct"):
            check(number(goal.get(k, 0), k) <= 100, "Probabilité maximale de 100 %")
        rows = goal["any_of"]
        check(isinstance(rows, list) and 1 <= len(rows) <= 32, "De 1 à 32 combinaisons par objectif")
        patterns[key] = []
        for need in rows:
            check(isinstance(need, dict) and need and need.keys() <= deck.keys(), "Condition vide ou inconnue")
            patterns[key].append([(index[k], integer(n, key, 1, 500)) for k, n in need.items()])
    policy = plan.get("policy", {"mode": "none"})
    check(isinstance(policy, dict) and policy.get("mode") in ("none", "swap", "redraw"), "Politique inconnue")
    mode = policy["mode"]
    fields(policy, "mode", {"none": "", "swap": "max_cost", "redraw": "keep"}[mode], "Politique")
    if mode == "swap":
        integer(policy.get("max_cost"), "max_cost")
    if mode == "redraw":
        check(named(policy.get("keep")) and policy["keep"] in goals, "Objectif de conservation inconnu")
    return policy, patterns


def audit(plan):
    policy, patterns = validate(plan)
    counts = tuple(g["count"] for g in plan["deck"].values())
    costs = tuple(g["cost"] for g in plan["deck"].values())
    n, size = sum(counts), plan["hand"]
    work = 0

    def charge():
        nonlocal work
        work += 1
        check(work <= MAX_WORK, "Trop de combinaisons. Regrouper les cartes équivalentes")

    def hits(cards, key):
        return any(all(cards[i] >= amount for i, amount in need) for need in patterns[key])

    def hands(stock, draw):
        """Distribution multivariée sans remise sur les compositions non ordonnées."""
        denominator = comb(sum(stock), draw)
        rest = [0] * (len(stock)+1)
        for i in reversed(range(len(stock))):
            rest[i] = rest[i+1]+stock[i]

        def extend(i, left, prefix, ways):
            if i == len(stock):
                charge()
                yield prefix, Fraction(ways, denominator)
                return
            for k in range(max(0, left-rest[i+1]), min(stock[i], left)+1):
                yield from extend(i+1, left-k, prefix+(k,), ways*comb(stock[i], k))

        yield from extend(0, draw, (), 1)

    base = dict(hands(counts, size))
    adjusted = defaultdict(Fraction)
    changed = Fraction(0)
    for hand, prob in base.items():
        if policy["mode"] == "redraw" and not hits(hand, policy["keep"]):
            changed += prob
            continue
        if policy["mode"] != "swap" or any(k and c <= policy["max_cost"] for k, c in zip(hand, costs)):
            adjusted[hand] += prob
            continue
        eligible = [i for i, c in enumerate(costs) if c <= policy["max_cost"] and counts[i]]
        if not eligible:
            adjusted[hand] += prob
            continue
        highest = max(c for k, c in zip(hand, costs) if k)
        expensive = [i for i, c in enumerate(costs) if c == highest and hand[i]]
        pairs = sum(counts[i] for i in eligible)*sum(hand[j] for j in expensive)
        changed += prob
        for i in eligible:
            for j in expensive:
                charge()
                new = list(hand)
                new[i] += 1
                new[j] -= 1
                adjusted[tuple(new)] += prob * Fraction(counts[i]*hand[j], pairs)
    if policy["mode"] == "redraw":
        for hand, prob in base.items():
            adjusted[hand] += prob * changed
    check(sum(adjusted.values()) == 1, "Masse de probabilité incohérente")
    draws = plan.get("draws", 0)
    final = defaultdict(Fraction)
    if draws:
        for hand, prob in adjusted.items():
            rest = [a-b for a, b in zip(counts, hand)]
            for extra, chance in hands(rest, draws):
                total = tuple(a+b for a, b in zip(hand, extra))
                final[total] += prob*chance
    else:
        final = adjusted
    check(sum(final.values()) == 1, "Masse après pioche incohérente")
    issues, outcomes = [], {}
    for key, goal in plan["goals"].items():
        def chance(table):
            return sum((p for h, p in table.items() if hits(h, key)), Fraction(0))

        raw, opening, later = chance(base), chance(adjusted), chance(final)
        for label, rate, target in (("OPENING", opening, "min_open_pct"), ("DRAW", later, "min_pct")):
            if rate*100 < Fraction(str(goal.get(target, 0))):
                issues.append(dict(code=label, detail=f"{key} • {float(rate*100):.3f} % "
                                   f"pour {goal[target]} % demandés"))
        outcomes[key] = dict(raw_pct=float(raw*100), opening_pct=float(opening*100),
                             final_pct=float(later*100), exact=[str(raw), str(opening), str(later)])
    return finish(plan["name"], issues, cards=n, hand=size, draws=draws, policy=policy["mode"],
                  changed_pct=float(changed*100), outcomes=outcomes)


def render(r):
    lines = [f"Main de {r['hand']} sur {r['cards']} • {r['changed_pct']:.2f} % de corrections ou relances"]
    for key, row in r["outcomes"].items():
        lines.append(f"{key} • brut {row['raw_pct']:.3f} % • départ {row['opening_pct']:.3f} % "
                     f"• après {r['draws']} pioche(s) {row['final_pct']:.3f} %")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
