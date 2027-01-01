"""Dimensionner puis implanter le mobilier d’après les usages et l’histoire d’un lieu."""

from decimal import Decimal, ROUND_CEILING
from collections import defaultdict, deque

from audit import check, fields, named, number
from design_cli import finish, integer, run
import furniture


def reachable(grid):
    """Ne pas compter les poches de sol hors d’atteinte dans les besoins de la pièce."""
    start = next((row.index("D"), y) for y, row in enumerate(grid) if "D" in row)
    seen, todo = {start}, deque([start])
    while todo:
        x, y = todo.popleft()
        for a,b in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if (0 <= b < len(grid) and 0 <= a < len(grid[0]) and
                    (a,b) not in seen and grid[b][a] != "#"):
                seen.add((a,b))
                todo.append((a,b))
    return seen


def validate(spec):
    fields(spec, "name grid cell_m peak activity_pct abandoned_pct history max_floor_pct sets",
           "min_gap seed max_states", "Décor")
    check(.01 <= number(spec["cell_m"],"cell_m") <= 1000, "Échelle hors limites")
    for key in ("activity_pct", "abandoned_pct", "max_floor_pct"):
        integer(spec[key], key, 0, 100)
    use, history, catalog = spec["peak"], spec["history"], spec["sets"]
    check(isinstance(use, dict) and use and all(map(named,use)), "Fréquentation par usage requise")
    for key, peak in use.items():
        integer(peak, key, 0, 100000)
    check(isinstance(history, list) and all(map(named,history)) and len(set(history)) == len(history),
          "Événements historiques distincts requis")
    check(isinstance(catalog,dict) and 1 <= len(catalog) <= 12 and all(map(named,catalog)),
          "Prévoir de 1 à 12 familles")
    recipes = {}
    for key, item in catalog.items():
        fields(item, "use state minimum limit priority props",
               "people_per_set m2_per_set event wall use_x rotations", key)
        check(named(item["use"]) and item["use"] in use, "Usage inconnu • "+key)
        state = item["state"]
        check(state in ("active","fixed","abandoned","trace"), "État inconnu • "+key)
        check(("event" in item) == (state == "trace") and ("event" not in item or named(item["event"])),
              "Chaque trace doit citer son événement et elle seule • "+key)
        low = integer(item["minimum"], key, 0, 32)
        integer(item["limit"], key, low, 32)
        integer(item["priority"], key, 0, 100)
        check("people_per_set" in item or "m2_per_set" in item, "Donner au moins une unité de besoin • "+key)
        if "people_per_set" in item:
            integer(item["people_per_set"], key, 1, 100000)
        if "m2_per_set" in item:
            check(.01 <= number(item["m2_per_set"], key) <= 1000000, "Surface unitaire hors limites")
        recipe = {k:item[k] for k in ("props","wall","use_x","rotations") if k in item}
        recipes[key] = dict(recipe, quota=[0,0,0])
    layout = {k:spec[k] for k in ("name","grid","min_gap","seed","max_states") if k in spec}
    layout["recipes"] = recipes
    return layout, furniture.validate(layout)


def audit(spec):
    layout, shapes = validate(spec)
    grid = spec["grid"]
    catalog = spec["sets"]
    issues = []
    floor = reachable(grid)
    free = sum(grid[y][x]=="." for x,y in floor)
    area = Decimal(str(spec["cell_m"]))**2 * len(floor)
    budget = min(free, len(floor)*spec["max_floor_pct"]//100)
    factors = dict(fixed=10000, active=spec["activity_pct"]*(100-spec["abandoned_pct"]),
                   abandoned=100*spec["abandoned_pct"])
    needs = {}
    for key, item in sorted(catalog.items()):
        weight = (10000*int(item["event"] in spec["history"]) if item["state"] == "trace"
                  else factors[item["state"]])

        def demand(quantity, unit):
            return int((quantity * weight / (10000*Decimal(str(unit)))).to_integral_value(rounding=ROUND_CEILING))

        people = demand(Decimal(spec["peak"][item["use"]]), item["people_per_set"]) if "people_per_set" in item else 0
        surface = demand(area, item["m2_per_set"]) if "m2_per_set" in item else 0
        minimum = item["minimum"] if weight else 0
        raw = max(people, surface, minimum)
        target = min(raw, item["limit"])
        if people > item["limit"] and item["state"] in ("active","fixed"):
            issues.append(dict(code="SERVICE_CAP", detail=f"{key} • besoin de {people} postes pour un plafond de {item['limit']}"))
        needs[key] = dict(people=people, area=surface, factor_pct=weight/100, minimum=minimum,
                          requested=raw, target=target, allocated=minimum, footprint=len(shapes[key]["floor"]))
    # Un point d’usage distinct par ensemble, hors des circulations réservées.
    used = sum(n["minimum"]*n["footprint"] for n in needs.values())
    sites = sum(n["minimum"] for n in needs.values())
    if used > budget or used+sites > free:
        issues.append(dict(code="DRESS_FLOOR", detail=f"Minimum de {used} cases occupées et {sites} postes • "
                           f"plafond de {budget} cases sur {free} libres"))
    else:
        # Servir chaque famille une fois par tour de même priorité avant de la compléter.
        seats = sorted((-catalog[k]["priority"], j, k) for k,n in needs.items()
                       for j in range(n["target"]-n["minimum"]))
        for _, _, key in seats:
            n = needs[key]
            if used+n["footprint"] <= budget and used+n["footprint"]+sites+1 <= free:
                used += n["footprint"]
                sites += 1
                n["allocated"] += 1
        for key, n in needs.items():
            layout["recipes"][key]["quota"] = [n["minimum"], n["allocated"], n["allocated"]]
    result = None
    if not any(i["code"] == "DRESS_FLOOR" for i in issues):
        result = furniture.audit(layout)
        issues.extend(result["issues"])
    eligible = result is not None and result["feasible"] is True
    posts = defaultdict(list)
    if eligible:
        for group in result["groups"]:
            posts[group["recipe"]].append(group["use"])
    counts = {k:len(posts[k]) for k in needs}
    if eligible:
        for k, n in needs.items():
            if counts[k] < n["target"]:
                issues.append(dict(code="DRESS_SHORT", detail=f"{k} • {counts[k]} ensembles placés sur {n['target']} attendus"))
    final = result["grid"] if result else list(grid)
    occupied = sum(row.count("F") for row in final)
    return finish(spec["name"], issues, grid=final, cell_m=spec["cell_m"], area_m2=float(area),
                  free_cells=free, floor_limit=budget, used_cells=occupied, fill_pct=100*occupied/len(floor),
                  counts=counts, needs=needs, groups=result["groups"] if result else [],
                  placements=result["placements"] if result else [],
                  posts={k:sorted(points) for k,points in posts.items() if points},
                  states=result["states"] if result else 0, complete=result["complete"] if result else True,
                  feasible=result["feasible"] if result else False)


def render(r):
    lines = [f"Surface accessible • {r['area_m2']:g} m² • sol occupé {r['used_cells']} / {r['floor_limit']} cases",
             f"{len(r['groups'])} postes et {len(r['placements'])} objets"]
    for k,n in r["needs"].items():
        lines.append(f"{k} • besoin {n['requested']}, cible {n['target']}, budget {n['allocated']}, placés {r['counts'][k]}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
