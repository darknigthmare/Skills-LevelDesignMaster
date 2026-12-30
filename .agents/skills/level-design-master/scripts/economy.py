"""Rejouer les coûts, gains et prérequis d'un scénario de gestion ou de cartes."""
import argparse
import json
import sys
from pathlib import Path


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Clé JSON répétée • {key}")
        result[key] = value
    return result


def require(condition, message):
    if not condition:
        raise ValueError(message)


def named(key):
    return isinstance(key, str) and bool(key.strip())


def validate(plan):
    keys = {"name", "source", "initial", "actions", "sequence", "goal"}
    require(isinstance(plan, dict) and keys <= plan.keys() <= keys | {"limits", "observed"},
            "Champs requis ou inconnus. Consulter references/economie.md")
    require(named(plan["name"]) and plan["source"] in ("design", "trace"),
            "Nom de scénario et source design ou trace requis")
    start = plan["initial"]
    require(isinstance(start, dict) and start, "Stock initial vide ou invalide")

    def quantities(obj, context, minimum=0):
        require(isinstance(obj, dict), f"Table de quantités attendue • {context}")
        for key, value in obj.items():
            require(named(key) and key in start, f"Ressource inconnue • {context} • {key}")
            require(type(value) is int and value >= minimum,
                    f"Entier supérieur ou égal à {minimum} attendu • {context} • {key}")

    quantities(start, "initial")
    limits = plan.get("limits", {})
    quantities(limits, "limits")
    for key, limit in limits.items():
        require(start[key] <= limit, f"Stock initial au-dessus du plafond • {key}")
    quantities(plan["goal"], "goal", 1)
    require(plan["goal"], "Objectif vide")
    actions = plan["actions"]
    require(isinstance(actions, dict) and actions, "Catalogue d’actions vide ou invalide")
    for name, action in actions.items():
        require(named(name) and isinstance(action, dict) and action.keys() <= {"needs", "cost", "gain"},
                f"Action invalide • {name}")
        for field, obj in action.items():
            quantities(obj, f"{name}.{field}", 1)
        require(action.get("cost", {}) != action.get("gain", {}), f"Action sans effet • {name}")
    seq = plan["sequence"]
    require(isinstance(seq, list) and seq and all(named(a) and a in actions for a in seq),
            "Séquence vide, invalide ou contenant une action inconnue")
    if plan["source"] == "trace":
        obs = plan.get("observed")
        require(isinstance(obs, list) and len(obs) == len(seq), "Un relevé attendu après chaque action")
        for i, row in enumerate(obs, 1):
            quantities(row, f"observed • étape {i}")
            require(row, f"Relevé vide • étape {i}")
    else:
        require("observed" not in plan, "Réserver observed à une trace")


def apply_action(stock, action, limits):
    """Vérifier l'état avant paiement, puis les plafonds après la transaction entière."""
    reasons = []
    for field in ("needs", "cost"):
        for key, amount in action.get(field, {}).items():
            if stock[key] < amount:
                reasons.append(f"{field} • {key} {stock[key]}/{amount}")
    if reasons:
        return stock, reasons
    after = stock.copy()
    for key, amount in action.get("cost", {}).items():
        after[key] -= amount
    for key, amount in action.get("gain", {}).items():
        after[key] += amount
        if key in limits and after[key] > limits[key]:
            reasons.append(f"plafond • {key} {after[key]}/{limits[key]}")
    return (stock if reasons else after), reasons


def simulate(plan):
    validate(plan)
    stock = plan["initial"].copy()
    limits = plan.get("limits", {})
    steps, issues = [], []

    def options():
        return [name for name, action in plan["actions"].items()
                if not apply_action(stock, action, limits)[1]]

    legal = options()
    for i, name in enumerate(plan["sequence"], 1):
        after, reasons = apply_action(stock, plan["actions"][name], limits)
        if reasons:
            issues.append(dict(code="BLOCKED", step=i, action=name, detail=reasons))
            break
        stock = after
        previous = legal
        legal = options()
        steps.append(dict(step=i, action=name, stock=stock,
                          unlocked=[a for a in legal if a not in previous]))
        if plan["source"] == "trace":
            diff = [f"{k} • simulé {stock[k]}, relevé {v}"
                    for k, v in plan["observed"][i - 1].items() if stock[k] != v]
            if diff:
                issues.append(dict(code="TRACE_MISMATCH", step=i, action=name, detail=diff))
                break
    gaps = {k: v - stock[k] for k, v in plan["goal"].items() if stock[k] < v}
    if gaps and not issues:
        issues.append(dict(code="GOAL_MISSED", detail=[f"{k} • manque {v}" for k, v in gaps.items()]))
    if gaps and not legal and not any(i["code"] == "TRACE_MISMATCH" for i in issues):
        issues.append(dict(code="NO_MOVE", detail=["Aucune action du catalogue disponible dans cet état"]))
    return dict(name=plan["name"], source=plan["source"], steps=steps, stock=stock,
                available=legal, missing=gaps, issues=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        report = simulate(plan)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"{report['name']} • simulation sur {report['source']}")
            for step in report["steps"]:
                print(f"{step['step']}. {step['action']} • {step['stock']}")
                if step["unlocked"]:
                    print("   Nouvellement disponibles • " + ", ".join(step["unlocked"]))
            for issue in report["issues"]:
                where = f"étape {issue['step']} • {issue['action']} • " if "step" in issue else ""
                print(f"[{issue['code']}] {where}" + " / ".join(issue["detail"]))
            print("Actions disponibles • " + (", ".join(report["available"]) or "aucune"))
            if not report["issues"]:
                print("Objectif atteint sur cette séquence simulée.")
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        print(f"Entrée invalide • {exc}", file=sys.stderr)
        return 2
    return int(bool(report["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
