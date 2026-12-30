"""Mesurer le recouvrement à l'écran et trouver les décors à décaler sur toutes les vues."""

from itertools import combinations
from audit import check, fields, named, number
from design_cli import finish, integer, run


def clip(a, b):
    x, y = max(a[0], b[0]), max(a[1], b[1])
    u, v = min(a[2], b[2]), min(a[3], b[3])
    return (x, y, u, v) if u > x and v > y else None


def area(rect):
    return (rect[2]-rect[0])*(rect[3]-rect[1]) if rect else 0


def union(rects):
    """Union exacte des rectangles opaques, sans additionner deux fois les intersections."""
    xs = sorted({v for r in rects for v in (r[0], r[2])})
    total = 0
    for a, b in zip(xs, xs[1:]):
        spans = sorted((y, v) for x, y, u, v in rects if x < b and u > a)
        end = float("-inf")
        for lo, hi in spans:
            total += max(0, hi-max(lo, end))*(b-a)
            end = max(hi, end)
    return total


def validate(spec):
    fields(spec, "name frames", "adjustable", "Cadrage")
    frames, options = spec["frames"], spec.get("adjustable", {})
    check(named(spec["name"]) and isinstance(frames, dict) and frames and all(map(named, frames)),
          "Nom et vues requises")
    check(isinstance(options, dict) and len(options) <= 12, "Jusqu’à 12 décors ajustables")
    decor, work = set(), 0
    for k, f in frames.items():
        fields(f, "size layers required max_fill_pct", "max_enemies", k)
        check(isinstance(f["size"], list) and len(f["size"]) == 2, "Dimensions requises")
        for n in f["size"]:
            integer(n, k, 1, 100000)
        check(number(f["max_fill_pct"], k) <= 100, "Taux d’occupation hors limites")
        integer(f.get("max_enemies", 0), k)
        items, required = f["layers"], f["required"]
        check(isinstance(items, list) and len(items) <= 150 and isinstance(required, dict)
              and all(map(named, required)), "Vue incorrecte ou plus de 150 emprises")
        ids = set()
        for item in items:
            fields(item, "id kind rect", "", k)
            name, rect, kind = item["id"], item["rect"], item["kind"]
            check(named(name) and name not in ids and kind in ("decor", "enemy", "cue", "hud", "actor"),
                  "Type ou identifiant invalide")
            ids.add(name)
            if kind == "decor":
                decor.add(name)
            else:
                check(name not in options, "Seul un décor peut être ajustable")
            check(isinstance(rect, list) and len(rect) == 4 and
                  all(type(v) in (float, int) and abs(v) <= 1e7 for v in rect) and
                  rect[2]-rect[0] >= .00001 and rect[3]-rect[1] >= .00001, "Rectangle invalide")
        for name, rule in required.items():
            fields(rule, "min_visible_pct", "min_area_px", name)
            check(number(rule["min_visible_pct"], name, True) <= 100 and name not in options,
                  "Visibilité requise ou élément ajustable incohérent")
            number(rule.get("min_area_px", 0), name)
        work += (len(items)+1)**3 + len(required)
    check(options.keys() <= decor, "Décor à ajuster absent")
    for key, price in options.items():
        integer(price, key)
    check(work*2**len(options) <= 18000000, "Découper les vues ou limiter les décors ajustables")


def inspect(frames, removed):
    reports, issues = {}, []
    for key, f in frames.items():
        w, h = f["size"]
        screen, front, fill = (0, 0, w, h), [], []
        enemies, marks = 0, {}
        for item in f["layers"]:
            name, rect = item["id"], item["rect"]
            if name in removed:
                continue
            box = clip(screen, rect)
            hits = [(label, hit) for label, other in front if (hit := clip(box, other))] if box else []
            visible = max(0, area(box)-union([hit for _, hit in hits]))
            if name in f["required"]:
                marks[name] = dict(area_px=visible, visible_pct=100*visible/area(rect),
                                   blockers=[label for label, _ in hits],
                                   clipped=area(box) < area(rect))
            if box:
                front.append((name, box))
                if item["kind"] in ("decor", "actor", "enemy", "hud"):
                    fill.append(box)
                if visible > 1e-8 and item["kind"] == "enemy":
                    enemies += 1
        for name, rule in f["required"].items():
            if name not in marks:
                issues.append(dict(code="MISSING_CUE", detail=f"{key} • {name} absent de la projection"))
                continue
            m = marks[name]
            if m["visible_pct"] + 1e-7 < rule["min_visible_pct"] or m["area_px"] + 1e-7 < rule.get("min_area_px", 0):
                issues.append(dict(code="MASKED", detail=f"{key} • {name} visible à {m['visible_pct']:.1f} % "
                                   f"sur {m['area_px']:.1f} px²"))
        pct = union(fill)*100/(w*h)
        if pct > f["max_fill_pct"] + 1e-7:
            issues.append(dict(code="DENSE_VIEW", detail=f"{key} • occupation de {pct:.1f} %"))
        if enemies > f.get("max_enemies", enemies):
            issues.append(dict(code="SCREEN_ENEMIES", detail=f"{key} • {enemies} adversaires visibles"))
        reports[key] = dict(fill_pct=pct, enemies=enemies, marks=marks)
    return reports, issues


def audit(spec):
    validate(spec)
    frames, issues = inspect(spec["frames"], set())
    options = spec.get("adjustable", {})
    solution = None
    tested = 1
    if issues:
        for count in range(1, len(options)+1):
            groups = combinations(sorted(options), count)
            for price, ids in sorted((sum(options[k] for k in g), g) for g in groups):
                tested += 1
                revised, failed = inspect(spec["frames"], set(ids))
                if not failed:
                    solution = dict(move=list(ids), cost=price, frames=revised)
                    break
            if solution:
                break
    return finish(spec["name"], issues, frames=frames, tested=tested, proposal=solution)


def render(r):
    lines = [f"{k} • emprise {f['fill_pct']:.1f} % • adversaires visibles {f['enemies']}"
             for k, f in r["frames"].items()]
    if r["proposal"]:
        lines.append("Décors à déplacer hors champ • " + ", ".join(r["proposal"]["move"]))
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
