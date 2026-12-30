"""Contrôler des lignes de vue et d’action 2D ou 3D. Voir references/visibilite.md."""
import argparse
import json
import math
import sys
from pathlib import Path

from audit import check, fields, named, number, unique
from population import box, vector

CHANNELS = ("sight", "use", "fire")
VIEW = "at facing fov_deg range"


def labels(values, allowed, label):
    check(isinstance(values, list) and all(named(v) and v in allowed for v in values)
          and len(set(values)) == len(values), f"Références invalides ou répétées • {label}")


def validate_view(view, dim, label):
    vector(view["at"], dim, label)
    facing = vector(view["facing"], dim, label)
    check(0 < math.hypot(*facing) < math.inf, f"Direction nulle ou hors limites • {label}")
    check(number(view["fov_deg"], label, True) <= 360, f"Ouverture supérieure à 360° • {label}")
    number(view["range"], label, True)


def validate(plan):
    fields(plan, "name unit dimensions max_readable max_usable posts targets blocks",
           "threats routes", "Visibilité")
    dim = plan["dimensions"]
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    check(type(dim) is int and dim in (2, 3), "Choisir 2 ou 3 dimensions")
    for key in ("max_readable", "max_usable"):
        check(type(plan[key]) is int and plan[key] >= 0, f"Entier positif ou nul requis • {key}")
    for key in ("posts", "targets", "blocks", "threats", "routes"):
        obj = plan.get(key, {})
        check(isinstance(obj, dict) and all(map(named, obj)), f"Objet ou nom invalide • {key}")
    posts, targets = plan["posts"], plan["targets"]
    check(posts and targets, "Au moins un poste et une cible requis")
    for name, block in plan["blocks"].items():
        fields(block, "box", "channels", name)
        box(block["box"], dim, name)
        if "channels" in block:
            labels(block["channels"], CHANNELS, name)
            check(block["channels"], f"Aucun canal bloqué • {name}")

    for name, target in targets.items():
        fields(target, "kind points", "min_points read_range use", name)
        check(target["kind"] in ("objective", "landmark", "signal"), f"Rôle inconnu • {name}")
        points, count = target["points"], target.get("min_points", 1)
        check(isinstance(points, list) and type(count) is int and 1 <= count <= len(points),
              f"Nombre de points invalide • {name}")
        check(len({tuple(vector(p, dim, name)) for p in points}) == len(points),
              f"Point répété • {name}")
        if "read_range" in target:
            number(target["read_range"], name, True)
        if "use" in target:
            use = target["use"]
            fields(use, "at range", "needs_sight", name)
            vector(use["at"], dim, name)
            number(use["range"], name, True)
            check(type(use.get("needs_sight", True)) is bool, f"needs_sight invalide • {name}")

    for name, post in posts.items():
        fields(post, VIEW, "hand hit must_see must_hide must_use safe", name)
        validate_view(post, dim, name)
        for key in ("hand", "hit"):
            if key in post:
                vector(post[key], dim, name)
        check(type(post.get("safe", False)) is bool, f"safe invalide • {name}")
        for key in ("must_see", "must_hide", "must_use"):
            labels(post.get(key, []), targets, name + "." + key)
        check(not set(post.get("must_see", [])) & set(post.get("must_hide", [])),
              f"Requêtes de visibilité contradictoires • {name}")
        check(all("use" in targets[t] for t in post.get("must_use", [])),
              f"Point d’action manquant • {name}")

    for name, threat in plan.get("threats", {}).items():
        fields(threat, VIEW + " signal warning_s", "", name)
        validate_view(threat, dim, name)
        signal = threat["signal"]
        check(named(signal) and signal in targets and targets[signal]["kind"] == "signal",
              f"Signal invalide • {name}")
        number(threat["warning_s"], name)
    covered = set()
    for name, route in plan.get("routes", {}).items():
        check(isinstance(route, list) and route, f"Trajet vide • {name}")
        last = None
        for step in route:
            fields(step, "post at_s", "", name)
            key, now = step["post"], number(step["at_s"], name)
            check(named(key) and key in posts, f"Poste inconnu • {name}")
            check(now == 0 if last is None else now > last, f"Chronologie invalide • {name}")
            covered.add(key)
            last = now
    check(not plan.get("threats") or covered == set(posts), "Avec menace, inclure chaque poste dans un trajet")


def entry(origin, end, bounds):
    """Intersection du segment fermé avec chaque paire de faces, paramètre entre 0 et 1."""
    first, last = 0.0, 1.0
    for p, q, lo, hi in zip(origin, end, *bounds):
        if p == q:
            if not lo <= p <= hi:
                return None
            continue
        a, b = (lo - p) / (q - p), (hi - p) / (q - p)
        first = max(first, min(a, b))
        last = min(last, max(a, b))
        if first > last:
            return None
    return first


def probe(blocks, channel, origin, end, limit, view=None):
    delta = [q - p for p, q in zip(origin, end)]
    distance = math.hypot(*delta)
    check(math.isfinite(distance), "Distance hors limites")
    angle = None
    if view and distance:
        norm = math.hypot(*view["facing"])
        pairs = [(d / distance, f / norm) for d, f in zip(delta, view["facing"])]
        angle = math.degrees(2 * math.atan2(math.hypot(*(x - y for x, y in pairs)),
                                            math.hypot(*(x + y for x, y in pairs))))
    data = dict(distance=distance, angle_deg=angle, blocker=None)
    if distance > limit and not math.isclose(distance, limit, rel_tol=1e-12):
        return dict(data, result="range")
    if angle is not None and angle > view["fov_deg"] / 2 + 1e-10:
        return dict(data, result="cone")
    first = math.inf
    for key, block in blocks.items():
        if channel in block.get("channels", CHANNELS):
            t = entry(origin, end, block["box"])
            if t is not None and t < first:
                first, data["blocker"] = t, key
    return dict(data, result="blocked" if data["blocker"] else "clear")


def inspect_target(blocks, post, target):
    eye = post["at"]

    def sight(point):
        return probe(blocks, "sight", eye, point, post["range"], post)

    samples = [sight(p) for p in target["points"]]
    clear = [s for s in samples if s["result"] == "clear"]
    for ray in samples:
        ray["in_read_range"] = ray["distance"] <= target.get("read_range", math.inf)
    count = sum(s["in_read_range"] for s in clear)
    readable = count >= target.get("min_points", 1)
    action = handle = None
    usable = False
    if "use" in target:
        use = target["use"]
        action = probe(blocks, "use", post.get("hand", eye), use["at"], use["range"])
        if use.get("needs_sight", True):
            handle = sight(use["at"])
        usable = action["result"] == "clear" and (
            handle is None or (readable and handle["result"] == "clear"))
    return dict(glimpsed=bool(clear), readable=readable, usable=usable, samples=samples,
                points_in_read_range=count, action=action, handle=handle)


def explain(ray):
    if ray["result"] == "clear" and not ray.get("in_read_range", True):
        return "visible au-delà de la distance de lecture"
    return {"range": "hors de portée", "cone": "hors du cône",
            "blocked": f"masqué par {ray['blocker']}", "clear": "libre"}[ray["result"]]


def inspect_post(name, post, plan, report):
    blocks = plan["blocks"]
    targets = {k: inspect_target(blocks, post, t) for k, t in plan["targets"].items()}
    threats = {k: probe(blocks, "fire", t["at"], post.get("hit", post["at"]), t["range"], t)
               for k, t in plan.get("threats", {}).items()}
    exposed = [k for k, ray in threats.items() if ray["result"] == "clear"]
    if exposed and post.get("safe"):
        report("EXPOSED", f"{name} • poste à protéger exposé à {', '.join(exposed)}")
    for key in post.get("must_see", []):
        target = targets[key]
        if not target["readable"]:
            reasons = ", ".join(explain(ray) for ray in target["samples"])
            count = target["points_in_read_range"]
            need = plan["targets"][key].get("min_points", 1)
            report("MISSING_VIEW", f"{name} • {key} • {count}/{need} points lisibles • {reasons}")
    for key in post.get("must_hide", []):
        if targets[key]["glimpsed"]:
            report("EARLY_REVEAL", f"{name} • au moins un point visible de {key}")
    for key in post.get("must_use", []):
        target = targets[key]
        if not target["usable"]:
            why = explain(target["action"])
            if target["handle"]:
                why += " • visée " + explain(target["handle"])
                if not target["readable"]:
                    why += " • cible illisible"
            report("NO_USE", f"{name} • {key} • interaction {why}")
    readable, usable = ([k for k, t in targets.items() if t[key]] for key in ("readable", "usable"))
    for keys, budget, code in [(readable, "max_readable", "VISIBLE_CLUSTER"),
                               (usable, "max_usable", "USE_CLUSTER")]:
        goals = [k for k in keys if plan["targets"][k]["kind"] == "objective"]
        if len(goals) > plan[budget]:
            report(code, f"{name} • {len(goals)} objectifs pour {plan[budget]} prévus • {', '.join(goals)}")
    return dict(readable=readable, usable=usable, exposed=exposed, targets=targets, threats=threats)


def inspect_route(name, route, posts, threats, report):
    seen, warnings = {}, {}
    for step in route:
        key, now = step["post"], step["at_s"]
        for target in posts[key]["readable"]:
            seen.setdefault(target, now)
        for danger in posts[key]["exposed"]:
            if danger in warnings:
                continue
            threat = threats[danger]
            signal = threat["signal"]
            lead = now - seen[signal] if signal in seen else None
            warnings[danger] = dict(post=key, at_s=now, signal=signal, lead_s=lead)
            label = f"{name} • {key} à {now:g} s • {danger}"
            if lead is None:
                report("NO_CUE", f"{label} • signal {signal} illisible avant exposition")
            elif lead + 1e-9 < threat["warning_s"]:
                report("SHORT_CUE", f"{label} • {signal} lisible {lead:g} s avant, {threat['warning_s']:g} s prévues")
    return warnings


def inspect_origins(plan, report):
    # Une sonde dans le décor pourrait masquer une exposition ou une révélation.
    for name, block in plan["blocks"].items():
        channels = block.get("channels", CHANNELS)
        for key, post in plan["posts"].items():
            points = {"sight": post["at"], "use": post.get("hand", post["at"]),
                      "fire": post.get("hit", post["at"])}
            inside = [c for c in channels if entry(points[c], points[c], block["box"]) == 0]
            if inside:
                report("INSIDE", f"{key} • sonde dans {name} ou sur sa surface • {', '.join(inside)}")
        if "fire" in channels:
            for key, threat in plan.get("threats", {}).items():
                if entry(threat["at"], threat["at"], block["box"]) == 0:
                    report("INSIDE", f"{key} • origine du tir dans {name} ou sur sa surface")


def audit(plan):
    validate(plan)
    issues = []

    def report(code, detail):
        issues.append(dict(code=code, detail=detail))

    inspect_origins(plan, report)
    posts = {k: inspect_post(k, p, plan, report) for k, p in plan["posts"].items()}
    routes = {k: inspect_route(k, r, posts, plan.get("threats", {}), report)
              for k, r in plan.get("routes", {}).items()}
    return dict(name=plan["name"], unit=plan["unit"], status="review" if issues else "within_model",
                issues=issues, posts=posts, routes=routes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique))
    except (OSError, ValueError, OverflowError, RecursionError) as err:
        print(f"Plan invalide • {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        print(result["name"])
        for name, post in result["posts"].items():
            print(f"{name} • lisibles {post['readable']} • utilisables {post['usable']} • dangers {post['exposed']}")
        for issue in result["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
        if not result["issues"]:
            print("Postes dans les limites déclarées. Vérifier les intervalles en jeu.")
    return int(bool(result["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
