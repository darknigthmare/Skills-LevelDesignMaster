"""Simuler ateliers, stocks et trajets d'une chaîne de construction."""

import argparse
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from audit import check, fields, named, unique


def amount(value, key, low=1):
    check(type(value) is int and low <= value <= 10**9, f"Quantité ou délai invalide • {key}")


def validate(plan):
    fields(plan, "name workshops goal horizon_s", "", "Chaîne")
    ws, goal = plan["workshops"], plan["goal"]
    check(named(plan["name"]) and isinstance(ws, dict) and 1 <= len(ws) <= 128 and all(map(named, ws)),
          "Prévoir entre 1 et 128 ateliers nommés")
    amount(plan["horizon_s"], "horizon_s")
    check(plan["horizon_s"] * len(ws) <= 1000000, "Découper le scénario, un million d'ateliers-secondes maximum")
    fields(goal, "workshop amount by_s", "first_by_s min_per_min", "Commande")
    root = goal["workshop"]
    check(named(root) and root in ws, "Atelier de livraison inconnu")
    for key in goal.keys() - {"workshop"}:
        amount(goal[key], key)
    check(goal.get("first_by_s", 0) <= goal["by_s"] <= plan["horizon_s"], "Échéances incohérentes")
    owner = {}
    for key, w in ws.items():
        fields(w, "machines cycle_s batch store transport", "needs initial", key)
        for k in ("machines", "cycle_s", "batch", "store"):
            amount(w[k], key + "." + k)
        amount(w.get("initial", 0), key + ".initial", 0)
        check(w.get("initial", 0) <= w["store"], f"Stock initial trop grand • {key}")
        needs = w.get("needs", {})
        check(isinstance(needs, dict), f"Recette invalide • {key}")
        for source, cost in needs.items():
            check(source in ws and source not in owner and source != root and source != key,
                  f"Source inconnue, partagée ou cyclique • {source}")
            amount(cost, source)
            owner[source] = key
        truck = w["transport"]
        fields(truck, "fleet payload go_s back_s" + (" buffer" if key != root else ""), "", key)
        for k, v in truck.items():
            amount(v, key + "." + k, 0 if k == "back_s" else 1)
    # Chaque fournisseur livre un seul client. Visiter le client avant ses fournisseurs.
    order = [root]
    for key in order:
        order.extend(sorted(ws[key].get("needs", {})))
    check(len(order) == len(ws), "Branche isolée ou cycle dans les ateliers")
    return order, owner


def rates(workshops, order, owner, report):
    """Plafonds de production soutenable, ramenés à l'unité finale."""
    factors = {order[0]: Fraction(1)}
    ceilings = {}
    for key in order:
        w = workshops[key]
        batch, store = w["batch"], w["store"]
        t = w["transport"]
        if store < batch:
            report("STORE", f"{key} • lot de {batch} pour {store} places de sortie")
        cap = min(t["payload"], store)
        if key in owner:
            cost = workshops[owner[key]]["needs"][key]
            if cost > t["buffer"]:
                report("BUFFER", f"{key} → {owner[key]} • {cost} requis pour {t['buffer']} places d’entrée")
            cap = min(cap, t["buffer"])
            ceilings[key + " • entrée"] = Fraction(60*t["buffer"], t["go_s"])/factors[key]
        machine_slots = min(w["machines"], store//batch)
        ceilings[key + " • production"] = Fraction(60*machine_slots*batch, w["cycle_s"])/factors[key]
        ceilings[key + " • transport"] = Fraction(60*t["fleet"]*cap, t["go_s"]+t["back_s"])/factors[key]
        for source, amount_needed in w.get("needs", {}).items():
            factors[source] = factors[key] * Fraction(amount_needed, batch)
    return ceilings


def simulate(plan, order, owner):
    ws, goal = plan["workshops"], plan["goal"]
    stats = {k: Counter(ready=w.get("initial", 0), busy=0, away=0, inbound=0, received=0,
                        produced=0, consumed=0, shipped=0, deliveries=0, trips=0, busy_machine_s=0,
                        input_wait_machine_s=0, output_wait_machine_s=0, fleet_wait_s=0, buffer_wait_s=0)
             for k, w in ws.items()}
    # Un événement agrège tous les lots du même atelier à la même seconde.
    finish, arrive, returned = {}, {}, {}
    delivered = by_due = 0
    first = reached = None
    for now in range(plan["horizon_s"] + 1):
        for key in order:
            w, s = ws[key], stats[key]
            index = now, key
            done = finish.pop(index, 0)
            s["busy"] -= done
            s["produced"] += done*w["batch"]
            s["ready"] += done*w["batch"]
            s["away"] -= returned.pop(index, 0)
            cargo = arrive.pop(index, 0)
            s["inbound"] -= cargo
            s["deliveries"] += cargo
            if key in owner:
                s["received"] += cargo
            elif cargo:
                if not delivered:
                    first = now
                delivered += cargo
                if reached is None and delivered >= goal["amount"]:
                    reached = now
        if now == goal["by_s"]:
            by_due = delivered
        if now == plan["horizon_s"]:
            break

        for key in order:
            w, s = ws[key], stats[key]
            t = w["transport"]
            free = t["fleet"] - s["away"]
            room = t["buffer"] - s["received"] - s["inbound"] if key in owner else s["ready"]
            cargo = min(s["ready"], free*t["payload"], room)
            if cargo:
                trips = (cargo+t["payload"]-1)//t["payload"]
                arrive[now+t["go_s"], key] = cargo
                returned[now+t["go_s"]+t["back_s"], key] = trips
                s["ready"] -= cargo
                s["inbound"] += cargo
                s["shipped"] += cargo
                s["trips"] += trips
                s["away"] += trips
            if s["ready"]:
                if key in owner and room == cargo:
                    s["buffer_wait_s"] += 1
                elif s["away"] == t["fleet"]:
                    s["fleet_wait_s"] += 1

            needs = w.get("needs", {})
            idle = w["machines"] - s["busy"]
            space = (w["store"] - s["ready"])//w["batch"] - s["busy"]
            slots = min(idle, space)
            runs = min([slots] + [stats[src]["received"]//quantity for src, quantity in needs.items()])
            s["output_wait_machine_s"] += idle - slots
            s["input_wait_machine_s"] += slots - runs
            if runs:
                for src, quantity in needs.items():
                    stats[src]["received"] -= quantity*runs
                    stats[src]["consumed"] += quantity*runs
                s["busy"] += runs
                finish[now+w["cycle_s"], key] = runs
            s["busy_machine_s"] += s["busy"]
    return dict(first_s=first, goal_s=reached, by_due=by_due, delivered=delivered,
                workshops={k: dict(s) for k, s in stats.items()})


def audit(plan):
    order, owner = validate(plan)
    issues = []

    def report(code, detail):
        issues.append(dict(code=code, detail=detail))

    goal = plan["goal"]
    ceilings = rates(plan["workshops"], order, owner, report)
    ceiling = min(ceilings.values())
    limiting = [k for k, v in ceilings.items() if v == ceiling]
    if ceiling < goal.get("min_per_min", 0):
        report("RATE_CEILING", f"{', '.join(limiting)} • plafond de {float(ceiling):.4g} unités/min "
               f"pour {goal['min_per_min']} demandées")
    data = simulate(plan, order, owner)
    if data["first_s"] is None:
        report("NO_DELIVERY", f"Aucune livraison en {plan['horizon_s']} s")
    elif data["first_s"] > goal.get("first_by_s", plan["horizon_s"]):
        report("LATE_FIRST", f"Première livraison à {data['first_s']} s pour {goal['first_by_s']} s visées")
    if data["by_due"] < goal["amount"]:
        report("DEADLINE", f"{data['by_due']} sur {goal['amount']} livrés à {goal['by_s']} s")
    return dict(name=plan["name"], status="review" if issues else "within_model", issues=issues,
                goal=goal, horizon_s=plan["horizon_s"], ceiling_per_min=float(ceiling),
                limiting=limiting, **data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        p = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = audit(p)
    except (OSError, ValueError, ArithmeticError, RecursionError) as err:
        print(f"Chaîne invalide • {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        def fmt(t):
            return "non observée" if t is None else f"{t} s"

        print(f"{result['name']} • première livraison {fmt(result['first_s'])} • commande {fmt(result['goal_s'])}")
        print(f"Livrés à l’échéance • {result['by_due']} sur {p['goal']['amount']}")
        print(f"Plafond théorique • {result['ceiling_per_min']:.3g} unités/min • {', '.join(result['limiting'])}")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
