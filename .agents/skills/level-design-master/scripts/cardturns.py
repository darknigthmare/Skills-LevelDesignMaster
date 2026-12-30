"""Vérifier une main et des pioches données contre les règles des premiers tours."""

from collections import Counter, deque

from audit import check, fields, named
from design_cli import finish, integer, run
from economy import apply_action


def validate(plan):
    fields(plan, "name deck hand rules initial turns", "limits max_states", "Duel")
    deck, rules, initial, turns = (plan[k] for k in ("deck", "rules", "initial", "turns"))
    check(named(plan["name"]), "Nom requis")
    for data in (deck, initial):
        check(isinstance(data, dict) and 1 <= len(data) <= 24 and all(map(named, data)),
              "De 1 à 24 familles et de 1 à 24 ressources nommées")
    check(isinstance(rules, dict) and rules.keys() == deck.keys(), "Une règle par famille requise")
    check(isinstance(turns, list) and 1 <= len(turns) <= 12, "De 1 à 12 tours requis")

    def quantities(data, keys, label, low=1):
        check(isinstance(data, dict) and data.keys() <= keys.keys(), f"Quantités ou noms invalides • {label}")
        for key, n in data.items():
            integer(n, key, low)

    limits = plan.get("limits", {})
    quantities(limits, initial, "limits", 0)

    def stock(data, label):
        quantities(data, initial, label, 0)
        for key, n in data.items():
            check(key not in limits or n <= limits[key], f"Plafond dépassé • {label} • {key}")

    stock(initial, "initial")
    for key, group in deck.items():
        fields(group, "count cost", "", key)
        integer(group["count"], key, 0, 500)
        integer(group["cost"], key)
        rule = rules[key]
        fields(rule, "", "needs cost gain mana_gain max_per_turn", key)
        for field in ("needs", "cost", "gain"):
            quantities(rule.get(field, {}), initial, key)
        integer(rule.get("mana_gain", 0), key)
        integer(rule.get("max_per_turn", 1), key, 1, 500)
        check(rule.get("cost", {}) != rule.get("gain", {}) or rule.get("mana_gain"),
              f"Déclarer un effet • {key}")
    check(1 <= sum(g["count"] for g in deck.values()) <= 500, "Paquet de 1 à 500 cartes")
    quantities(plan["hand"], deck, "hand")
    seen = Counter(plan["hand"])
    for i, t in enumerate(turns, 1):
        fields(t, "mana", "draw set min_plays goal", f"Tour {i}")
        integer(t["mana"], "mana")
        integer(t.get("min_plays", 0), "min_plays", 0, 40)
        quantities(t.get("draw", {}), deck, "draw")
        quantities(t.get("goal", {}), initial, "goal")
        stock(t.get("set", {}), "set")
        seen.update(t.get("draw", {}))
    check(turns[-1].get("goal") or turns[-1].get("min_plays"),
          "Indiquer un objectif ou un nombre minimal de cartes à jouer au dernier tour")
    check(sum(seen.values()) <= 40, "Au plus 40 cartes en main initiale et pioches cumulées")
    for key, count in seen.items():
        check(count <= deck[key]["count"], f"Plus d’exemplaires en main et piochés que dans le paquet • {key}")
    return integer(plan.get("max_states", 10_000), "max_states", 1, 50_000)


def audit(plan):
    cap = validate(plan)
    cards, keys = tuple(plan["deck"]), tuple(plan["initial"])
    limits = plan.get("limits", {})
    turns = plan["turns"]
    initial = (tuple(plan["hand"].get(k, 0) for k in cards), tuple(plan["initial"].values()))

    def begin(previous, turn):
        hand, stock = previous
        return (tuple(n + turn.get("draw", {}).get(k, 0) for k, n in zip(cards, hand)),
                tuple(turn.get("set", {}).get(k, n) for k, n in zip(keys, stock)),
                turn["mana"], (0,) * len(cards))

    def moves(state):
        hand, values, mana, used = state
        stock = dict(zip(keys, values))
        affordable, blocked, legal = [], {}, {}
        for i, key in enumerate(cards):
            if not hand[i]:
                continue
            cost, rule = plan["deck"][key]["cost"], plan["rules"][key]
            after, reasons = apply_action(stock, rule, limits)
            if mana >= cost:
                affordable.append(key)
            else:
                reasons.append(f"mana • {mana}/{cost}")
            if used[i] >= rule.get("max_per_turn", 500):
                reasons.append("limite par tour")
            if reasons:
                blocked[key] = reasons
                continue
            next_hand, counts = list(hand), list(used)
            next_hand[i] -= 1
            counts[i] += 1
            legal[key] = (tuple(next_hand), tuple(after.values()),
                          mana - cost + rule.get("mana_gain", 0), tuple(counts))
        return legal, dict(affordable=affordable, legal=list(legal), blocked=blocked)

    def gaps(state, turn):
        stock = dict(zip(keys, state[1]))
        missing = {k: n - stock[k] for k, n in turn.get("goal", {}).items() if n > stock[k]}
        return dict(plays=max(0, turn.get("min_plays", 0) - sum(state[3])), stock=missing)

    def describe(state):
        return dict(hand={k: n for k, n in zip(cards, state[0]) if n},
                    stock=dict(zip(keys, state[1])), mana=state[2], **moves(state)[1])

    def replay(history):
        result, previous = [], initial
        for i, actions in enumerate(history):
            turn = turns[i]
            state = begin(previous, turn)
            start, plays = describe(state), []
            for card in actions:
                state = moves(state)[0][card]
                plays.append(dict(card=card, mana=state[2], stock=dict(zip(keys, state[1]))))
            result.append(dict(turn=i+1, start=start, plays=plays, end=describe(state), missing=gaps(state, turn)))
            previous = state[:2]
        return result

    first = describe(begin(initial, turns[0]))
    states, summaries = 0, []
    frontier = {initial: ()}

    def report(issues, complete, solution=None, failure=None):
        return finish(plan["name"], issues, complete=complete, states=states,
                      possible=True if solution else (False if complete else None),
                      first=first, turns=summaries, solution=solution, failure=failure)

    for i, turn in enumerate(turns, 1):
        # Deux fins équivalentes ne se distinguent plus après le renouvellement du mana.
        queue, seen, exits = deque(), set(), {}
        affordable, legal, playable = set(), set(), set()
        starts = dead = 0
        failure = None

        def limited():
            proof = replay(next(iter(exits.values()))) if i == len(turns) and exits else None
            return report([dict(code="SEARCH_LIMIT", detail=f"Budget atteint au tour {i}")], False, proof)

        for previous, history in frontier.items():
            state = begin(previous, turn)
            if state not in seen:
                if states >= cap:
                    return limited()
                seen.add(state)
                states += 1
                queue.append((state, history, ()))
        while queue:
            state, history, actions = queue.popleft()
            children, info = moves(state)
            if not actions:
                starts += 1
                dead += int(not children)
                affordable.update(info["affordable"])
                legal.update(children)
            playable.update(children)
            missing = gaps(state, turn)
            if not missing["stock"] and not missing["plays"]:
                exits.setdefault(state[:2], history + (actions,))
            if not children and failure is None:
                failure = history + (actions,)
            for key, child in children.items():
                if child not in seen:
                    if states >= cap:
                        return limited()
                    states += 1
                    seen.add(child)
                    queue.append((child, history, actions + (key,)))
        summaries.append(dict(turn=i, starts=starts, dead_starts=dead, ends=len(exits),
                              affordable=sorted(affordable), legal=sorted(legal), playable=sorted(playable)))
        if not exits:
            if not legal:
                code = "NO_LEGAL_PLAY"
                detail = ("Carte abordable mais aucune action légale" if affordable
                          else "Aucune carte abordable en main")
            else:
                code, detail = "TURN_GOAL", "Aucune suite légale ne remplit tous les objectifs"
            return report([dict(code=code, detail=f"Tour {i} • {detail}")], True, failure=replay(failure))
        frontier = exits
    return report([], True, solution=replay(next(iter(frontier.values()))))


def render(r):
    lines = [f"États explorés {r['states']} • familles abordables au départ {len(r['first']['affordable'])}"
             f" • familles jouables {len(r['first']['legal'])}"]
    for turn in r["solution"] or r["failure"] or ():
        actions = " → ".join(p["card"] for p in turn["plays"]) or "aucune carte jouée"
        lines.append(f"Tour {turn['turn']} • {actions} • mana restant {turn['end']['mana']}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
