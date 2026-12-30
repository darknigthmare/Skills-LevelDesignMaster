"""Mesurer en temps d’accès la part desservie d’une surface jouable."""

import argparse
import heapq
import json
import math
import sys
from pathlib import Path

from audit import check, fields, named, number, unique

LIMIT = 200_000
EPS = 1e-9
ORTHO = ((1, 0), (0, 1), (-1, 0), (0, -1))
DIAG = ((1, 1), (-1, 1), (1, -1), (-1, -1))


def validate(plan):
    fields(plan, "name unit origin step speed rows moves starts groups", "", "Surface")
    check(named(plan["name"]) and named(plan["unit"]), "Nom et unité requis")
    rows = plan["rows"]
    check(isinstance(rows, list) and rows and all(named(line) for line in rows),
          "Carte rectangulaire requise")
    w, h = len(rows[0]), len(rows)
    check(w*h <= LIMIT and all(len(line) == w and set(line) <= {"#", "."} for line in rows),
          "Taille, largeur ou symboles de carte invalides")
    check(type(plan["moves"]) is int and plan["moves"] in (4, 8), "Choisir 4 ou 8 directions")
    step = number(plan["step"], "step", True)
    cost = number(step / number(plan["speed"], "speed", True), "durée d’un pas", True)
    check(math.isfinite(cost * w*h*2), "Durée hors limites")
    origin = plan["origin"]
    check(isinstance(origin, list) and len(origin) == 2 and
          all(type(v) in (float, int) and math.isfinite(v) and
              math.isfinite(v + step*max(w, h)) and v + step != v for v in origin),
          "Origine et pas incompatibles")

    def index(point, label):
        check(isinstance(point, list) and len(point) == 2 and all(
            type(n) in (float, int) and math.isfinite(n) for n in point), f"Position invalide • {label}")
        xy = [(n-o)/step for n, o in zip(point, origin)]
        check(all(math.isfinite(v) and abs(v - round(v)) < 1e-6 for v in xy),
              f"Position hors grille d’échantillonnage • {label}")
        x, y = map(round, xy)
        check(0 <= x < w and 0 <= y < h and rows[y][x] == ".", f"Position impraticable • {label}")
        return y*w+x

    for key in ("starts", "groups"):
        check(isinstance(plan[key], dict) and plan[key] and all(map(named, plan[key])),
              f"Table nommée non vide requise • {key}")
    check(w*h*(len(plan["starts"]) + len(plan["groups"])) <= 4_000_000,
          "Trop de combinaisons. Découper par étage, secteur ou famille")
    starts = {k: index(v, k) for k, v in plan["starts"].items()}
    sites, work = {}, 0
    for kind, group in plan["groups"].items():
        fields(group, "within_s sites", "min_pct max_near_start radius", kind)
        number(group["within_s"], kind + ".within_s", True)
        check(number(group.get("min_pct", 0), "min_pct") <= 100, "Pourcentage supérieur à 100")
        maximum = group.get("max_near_start", 0)
        check(type(maximum) is int and maximum >= 0, "max_near_start doit être un entier positif ou nul")
        entries = group["sites"]
        check(isinstance(entries, dict) and all(map(named, entries)), "Table de sites requise")
        rad = number(group.get("radius", 0), "radius") / step
        check(math.isfinite(rad), "Rayon hors limites")
        span = 2*math.floor(rad)+1
        work += len(entries) * min(w, span) * min(h, span) * (1 + len(starts))
        check(work <= 4_000_000, "Trop de points d’accès à comparer. Découper le relevé")
        sites[kind] = {}
        for label, point in entries.items():
            pos = index(point, label)
            x, y = pos % w, pos // w
            r = math.floor(rad)
            sites[kind][label] = [j*w+i for j in range(max(0, y-r), min(h, y+r+1))
                                  for i in range(max(0, x-r), min(w, x+r+1))
                                  if rows[j][i] == "." and math.hypot(i-x, j-y) <= rad + EPS]
    return starts, sites, cost


def distances(rows, moves, seeds):
    w, h = len(rows[0]), len(rows)
    queue = [(0.0, i) for i in set(seeds)]
    heapq.heapify(queue)
    values = [math.inf] * (w*h)
    for _, i in queue:
        values[i] = 0.0
    directions = ORTHO + DIAG if moves == 8 else ORTHO
    diagonal = math.sqrt(2)
    while queue:
        current, i = heapq.heappop(queue)
        if current > values[i]:
            continue
        x, y = i % w, i // w
        for dx, dy in directions:
            a, b = x+dx, y+dy
            if not (0 <= a < w and 0 <= b < h) or rows[b][a] == "#":
                continue
            if dx and dy and (rows[y][a] == "#" or rows[b][x] == "#"):
                continue
            nxt = b*w+a
            candidate = current + (diagonal if dx and dy else 1)
            if candidate < values[nxt]:
                values[nxt] = candidate
                heapq.heappush(queue, (candidate, nxt))
    return values


def audit(plan, *, include_times=False):
    starts, sites, cost = validate(plan)
    rows = plan["rows"]
    w, h = len(rows[0]), len(rows)
    flat = "".join(rows)
    cells = [i for i, tile in enumerate(flat) if tile == "."]
    issues, groups = [], {}

    def position(i):
        return [v + n*plan["step"] for v, n in zip(plan["origin"], (i % w, i // w))]

    def flag(code, kind, detail):
        issues.append(dict(code=code, detail=f"{kind} • {detail}"))

    for kind, locations in sites.items():
        spec = plan["groups"][kind]
        limit = spec["within_s"]
        dist = distances(rows, plan["moves"], (i for area in locations.values() for i in area))
        times = [d*cost for d in dist]
        finite = [i for i in cells if math.isfinite(times[i])]
        covered = sum(times[i] <= limit + EPS for i in finite)
        pct = covered * 100 / len(cells)
        if pct + EPS < spec.get("min_pct", 0):
            flag("SPARSE", kind, f"{pct:.1f} % du sol desservi en {limit:g} s pour {spec['min_pct']:g} % visés")
        if not locations:
            flag("EMPTY", kind, "Aucun site déclaré")
        ordered = sorted(times[i] for i in finite)
        far = max(finite, key=times.__getitem__) if finite else None
        isolated = next((i for i in cells if math.isinf(times[i])), None)

        def band(i):
            if flat[i] == "#":
                return "#"
            if math.isinf(times[i]):
                return "X"
            if times[i] <= limit/2 + EPS:
                return "0"
            if times[i] <= limit + EPS:
                return "1"
            return "2" if times[i] <= 2*limit + EPS else "3"

        groups[kind] = dict(sites=len(locations), within_s=limit, covered=covered, coverage_pct=pct,
                            unreachable=len(cells) - len(finite),
                            isolated_at=position(isolated) if isolated is not None else None,
                            p50_s=ordered[math.ceil(.50*len(ordered))-1] if ordered else None,
                            p90_s=ordered[math.ceil(.90*len(ordered))-1] if ordered else None,
                            max_s=times[far] if far is not None else None,
                            farthest_at=position(far) if far is not None else None,
                            bands=["".join(band(j*w+i) for i in range(w)) for j in range(h)],
                            starts={})
        if include_times:
            groups[kind]["times"] = [t if math.isfinite(t) else None for t in times]
    for label, pos in starts.items():
        dist = distances(rows, plan["moves"], [pos])
        for kind, locations in sites.items():
            access = {}
            spec = plan["groups"][kind]
            near = []
            for name, area in locations.items():
                duration = min(dist[i] for i in area)*cost
                access[name] = duration if math.isfinite(duration) else None
                if duration <= spec["within_s"] + EPS:
                    near.append(name)
            if locations and all(t is None for t in access.values()):
                flag("CUT_OFF", kind, f"{label} • aucun site accessible")
            if len(near) > spec.get("max_near_start", math.inf):
                flag("STACKED", kind, f"{label} • {len(near)} sites en {spec['within_s']:g} s • "
                     + ", ".join(near))
            groups[kind]["starts"][label] = dict(near=near, seconds=access)
    return dict(name=plan["name"], unit=plan["unit"], cells=len(cells), groups=groups,
                starts=plan["starts"], speed=plan["speed"], step=plan["step"], origin=plan["origin"],
                locations={key: group["sites"] for key, group in plan["groups"].items()},
                issues=issues, status="review" if issues else "within_model")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        data = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        report = audit(data)
    except (ValueError, OSError, ArithmeticError, RecursionError) as exc:
        print(f"Surface invalide • {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        print(f"{report['name']} • {report['cells']} positions praticables")
        for key, group in report["groups"].items():
            print(f"{key} • {group['coverage_pct']:.1f} % en {group['within_s']:g} s "
                  f"• {group['unreachable']} positions isolées")
            if group["farthest_at"] is not None:
                print(f"  Maximum accessible • {group['max_s']:.2f} s en {group['farthest_at']}")
            for name, start in group["starts"].items():
                print(f"  {name} • {len(start['near'])} site(s) à portée sur {group['sites']}")
        for issue in report["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
