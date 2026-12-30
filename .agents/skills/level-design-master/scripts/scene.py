"""Comparer les repères, rôles et populations attendus à un instantané de la scène chargée."""

import math
from collections import Counter
from audit import check, fields, named, number
from design_cli import finish, integer, run


def audit(plan):
    fields(plan, "name scene phase unit dimensions tolerance anchors limits capture", "min_span_pct", "Scène")
    check(all(named(plan[k]) for k in ("name", "scene", "phase", "unit")), "Nom, scène, phase et unité requis")
    dim = integer(plan["dimensions"], "dimensions", 2, 3)
    number(plan["tolerance"], "tolerance")
    check(number(plan.get("min_span_pct", 0), "min_span_pct") <= 100, "Pourcentage invalide")
    cap = plan["capture"]
    fields(cap, "scene phase unit build source entities", "", "Instantané")
    check(all(named(cap[k]) for k in ("scene", "phase", "unit", "build")) and
          cap["source"] in ("synthetic", "game"), "Provenance ou version invalide")
    check(cap["unit"] == plan["unit"], "Convertir la capture dans l’unité du plan")
    anchors, limits = plan["anchors"], plan["limits"]
    check(isinstance(anchors, dict) and 1 <= len(anchors) <= 1500 and all(map(named, anchors)),
          "De 1 à 1 500 repères")
    check(isinstance(limits, dict) and all(map(named, limits)), "Rôles invalides")
    check(isinstance(cap["entities"], list) and len(cap["entities"]) <= 50000, "Maximum 50 000 entités")
    issues, entities = [], {}
    loaded, active = Counter(), Counter()

    def add(code, text):
        issues.append(dict(code=code, detail=text))

    def verify(e):
        check(named(e["role"]) and isinstance(e["at"], list) and len(e["at"]) == dim and
              all(type(x) in (float, int) and abs(x) <= 1e10 for x in e["at"]) and
              type(e["active"]) is bool, "Rôle, position ou activité invalide")

    for field in ("scene", "phase"):
        if plan[field] != cap[field]:
            add("WRONG_SCENE", f"{field} • {cap[field]} au lieu de {plan[field]}")
    for e in cap["entities"]:
        fields(e, "id role at active placeholder", "", "Entité")
        verify(e)
        key = e["id"]
        check(named(key) and type(e["placeholder"]) is bool, "Identifiant ou état provisoire invalide")
        if key in entities:
            add("DUPLICATE_ID", f"{key} • identifiant commun à plusieurs instances")
        else:
            entities[key] = e
        loaded[e["role"]] += 1
        active[e["role"]] += int(e["active"])
        if e["placeholder"]:
            add("PLACEHOLDER", f"{key} • élément provisoire dans la scène chargée")
    matches, missing = {}, []
    for key, target in anchors.items():
        fields(target, "role at active", "tolerance", key)
        verify(target)
        limit = number(target.get("tolerance", plan["tolerance"]), "tolerance")
        if key not in entities:
            missing.append(key)
            add("MISSING_ANCHOR", f"{key} • repère absent")
            continue
        found = entities[key]
        error = math.dist(found["at"], target["at"])
        matches[key] = dict(expected=target["at"], actual=found["at"], error=error, tolerance=limit)
        if error > limit + 1e-8:
            add("DISPLACED", f"{key} • écart de {error:.3g} {plan['unit']} pour {limit:g} admis")
        if target["role"] != found["role"]:
            add("ROLE_CHANGED", f"{key} • {found['role']} au lieu de {target['role']}")
        if target["active"] != found["active"]:
            add("ACTIVATION", f"{key} • vérifier le déclencheur d’activation")
    span = None
    if "min_span_pct" in plan:
        keys, longest, pair = list(anchors), 0, None
        for i, a in enumerate(keys):
            for b in keys[i+1:]:
                width = math.dist(anchors[a]["at"], anchors[b]["at"])
                if width > longest:
                    longest, pair = width, [a, b]
        check(pair is not None, "Au moins deux repères de positions distinctes pour mesurer l’étendue")
        if all(k in matches for k in pair):
            actual = math.dist(*(matches[k]["actual"] for k in pair))
            pct = number(actual / longest * 100, "étendue")
            span = dict(pair=pair, expected=longest, actual=actual, pct=pct)
            if pct + 1e-8 < plan["min_span_pct"]:
                add("SHRUNK", f"{' → '.join(pair)} • {pct:.1f} % de l’étendue prévue")
    roles = {}
    for key in sorted(loaded.keys() | limits.keys()):
        roles[key] = dict(loaded=loaded[key], active=active[key])
        if key not in limits:
            continue
        rule = limits[key]
        fields(rule, "loaded active", "", key)
        for label in ("loaded", "active"):
            pair = rule[label]
            check(isinstance(pair, list) and len(pair) == 2 and
                  integer(pair[0], key) <= integer(pair[1], key), "Bornes incohérentes")
            count = roles[key][label]
            if not pair[0] <= count <= pair[1]:
                kind = "chargés" if label == "loaded" else "actifs"
                add("SCENE_COUNT", f"{key} • {count} {kind} pour {pair[0]} à {pair[1]} visés")
        check(rule["active"][0] <= rule["loaded"][1], "Minimum actif supérieur à la capacité chargée")
    return finish(plan["name"], issues, source=cap["source"], build=cap["build"], scene=cap["scene"],
                  phase=cap["phase"], unit=plan["unit"], matches=matches, missing=missing, span=span, roles=roles)


def render(r):
    text = f"{r['build']} • {r['scene']} • {r['phase']} • {len(r['matches'])} repères retrouvés"
    if r["span"]:
        text += f" • {r['span']['pct']:.1f} % de l’étendue attendue"
    return text


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
