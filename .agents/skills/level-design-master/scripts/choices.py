"""Explorer les décisions légales et les événements d'un modèle économique discret."""
import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path

from economy import apply_action, named, require, unique, validate

MAX_STATES = 50_000
MAX_EVALUATIONS = 300_000


def settings(plan):
    require(isinstance(plan, dict) and plan.get("source") == "design",
            "Utiliser un plan de conception (source design), sans trace")
    base = {k: v for k, v in plan.items() if k not in ("events", "loss", "max_states")}
    actions = base.get("actions")
    require(isinstance(actions, dict) and actions, "Catalogue d’actions vide ou invalide")
    # Une séquence de référence est facultative. Valider les mêmes règles que dans economy.
    base.setdefault("sequence", [next(iter(actions))])
    validate(base)
    if "loss" in plan:
        validate(dict(base, goal=plan["loss"]))
    events = plan.get("events", [])
    require(isinstance(events, list) and all(named(a) and a in actions for a in events)
            and len(events) == len(set(events)), "Liste events invalide ou dupliquée")
    cap = plan.get("max_states", 10_000)
    require(type(cap) is int and 1 <= cap <= MAX_STATES, f"max_states entre 1 et {MAX_STATES}")
    return set(events), cap


def attractor(targets, reverse, outgoing, mandatory):
    """Prédécesseurs pouvant atteindre la cible, avec réponse universelle aux événements."""
    marked = set(targets)
    queue = deque(targets)
    remaining = {s: len(outgoing[s]) for s in mandatory}
    while queue:
        child = queue.popleft()
        for state in reverse[child]:
            if state in marked:
                continue
            if state in mandatory:
                remaining[state] -= 1
                if remaining[state]:
                    continue
            marked.add(state)
            queue.append(state)
    return marked


def audit(plan):
    events, cap = settings(plan)
    keys = tuple(plan["initial"])
    initial = tuple(plan["initial"][k] for k in keys)
    limits = plan.get("limits", {})
    auto = [a for a in plan["actions"] if a in events]
    player = [a for a in plan["actions"] if a not in events]
    parent = {initial: None}
    outgoing, reverse = {}, defaultdict(list)
    wins, losses, forced_turns = [], [], set()
    queue = deque([initial])
    evaluations = 0

    def witness(state):
        path = []
        end_stock = dict(zip(keys, state))
        while parent[state] is not None:
            state, action = parent[state]
            path.append(action)
        return {"actions": path[::-1], "stock": end_stock}

    def report():
        return dict(name=plan["name"], states=len(parent), evaluations=evaluations,
                    solution=witness(wins[0]) if wins else None,
                    defeat=witness(losses[0]) if losses else None)

    def cut(reason):
        return dict(**report(), status="incomplete", complete=False,
                    possible=True if wins else None, guaranteed=None, trap=None,
                    issues=[{"code": "SEARCH_LIMIT", "detail": f"Exploration partielle • {reason}"}])

    while queue:
        state = queue.popleft()
        stock = dict(zip(keys, state))
        outgoing[state] = {}
        win = all(stock[k] >= n for k, n in plan["goal"].items())
        lose = "loss" in plan and all(stock[k] >= n for k, n in plan["loss"].items())
        require(not (win and lose), "Victoire et défaite simultanées dans un état accessible")
        if win or lose:
            (wins if win else losses).append(state)
            continue
        for group in (auto, player):
            for name in group:
                if evaluations >= MAX_EVALUATIONS:
                    return cut("plafond des évaluations atteint")
                evaluations += 1
                after, reasons = apply_action(stock, plan["actions"][name], limits)
                if reasons:
                    continue
                nxt = tuple(after[k] for k in keys)
                if nxt not in parent:
                    if len(parent) >= cap:
                        return cut("plafond des états atteint")
                    parent[nxt] = state, name
                    queue.append(nxt)
                outgoing[state][name] = nxt
                reverse[nxt].append(state)
            if outgoing[state]:
                if group is auto:
                    forced_turns.add(state)
                break

    # Les événements permis sont des branches adverses. Une boucle sans sortie
    # forcée ne suffit donc jamais à prouver une victoire garantie.
    possible = attractor(wins, reverse, outgoing, set())
    guaranteed = attractor(wins, reverse, outgoing, forced_turns)
    can_end = attractor(wins + losses, reverse, outgoing, set())
    stuck = [state for state in parent if state not in can_end]
    dead_end = next((state for state in stuck if not outgoing[state]), None)
    trap = None
    issues = []
    if initial not in possible:
        issues.append(dict(code="UNWINNABLE", detail="Aucun chemin légal vers l’objectif"))
    elif initial not in guaranteed:
        issues.append(dict(code="NO_GUARANTEE", detail="La victoire dépend des événements"))
    if stuck:
        state = dead_end if dead_end is not None else stuck[0]
        trap = witness(state)
        trap["kind"] = "no_action" if not outgoing[state] else "no_terminal_reachable"
        issues.append(dict(code="TRAP", detail=f"{len(stuck)} état(s) sans fin accessible"))
    first = {name: {"possible": target in possible, "guaranteed": target in guaranteed,
                    "can_end": target in can_end}
             for name, target in outgoing[initial].items()}
    turn = ("terminal" if initial in wins or initial in losses else "event" if initial in forced_turns
            else "player" if first else "blocked")
    return dict(**report(), complete=True, possible=initial in possible,
                guaranteed=initial in guaranteed, initial_turn=turn, first_moves=first,
                trap=trap, trap_states=len(stuck), issues=issues,
                status="review" if issues else "within_model")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(plan)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"{result['name']} • {result['states']} états découverts")
            for key, label in (("solution", "Victoire possible"), ("defeat", "Défaite"),
                               ("trap", "Impasse")):
                if result[key]:
                    print(label + " • " + (" → ".join(result[key]["actions"]) or "dès le départ"))
            for issue in result["issues"]:
                print(f"[{issue['code']}] {issue['detail']}")
            if result["guaranteed"]:
                print("Une stratégie gagnante existe contre tous les événements modélisés.")
    except (ValueError, OSError, RecursionError, OverflowError) as err:
        print(f"Entrée invalide • {err}", file=sys.stderr)
        return 2
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
