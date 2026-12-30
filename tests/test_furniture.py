from collections import deque
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
from random import Random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import furniture


def lodge():
    return json.loads((SKILL / "assets/furniture.json").read_text(encoding="utf-8"))


def small(grid, quota=(1, 1, 1), **options):
    recipe = dict(quota=list(quota), props={"base": dict(kind="table", size=[1, 1], at=[0, 0])})
    return dict(name="Cabine", grid=grid, recipes={"table": recipe}, **options)


DIRS = ((0, 1), (-1, 0), (0, -1), (1, 0))


def points(grid, symbols):
    return {(x, y) for y, row in enumerate(grid) for x, s in enumerate(row) if s in symbols}


def walks(grid, blocked):
    cells = points(grid, "D=.") - blocked
    seen = {min(points(grid, "D"))}
    queue = deque(seen)
    while queue:
        x, y = queue.popleft()
        for i, j in DIRS:
            p = x+i, y+j
            if p in cells and p not in seen:
                seen.add(p)
                queue.append(p)
    return seen


def exhaustive(grid, gap):
    """Énumérer toutes les paires de tables et de postes sur une petite grille."""
    free, required = points(grid, "."), points(grid, "D=")
    choices = [((x, y), (x+i, y+j)) for x, y in free for i, j in DIRS if (x+i, y+j) in free]
    for (a, b), (c, d) in combinations(choices, 2):
        if len({a, b, c, d}) < 4 or abs(b[0]-d[0])+abs(b[1]-d[1]) < gap:
            continue
        if required | {b, d} <= walks(grid, {a, c}):
            return True
    return False


class Furniture(unittest.TestCase):
    def test_lodge(self):
        data = lodge()
        copy = deepcopy(data)
        report = furniture.audit(data)
        self.assertEqual(copy, data)
        self.assertEqual(report["counts"], {"entretien": 1, "rangement": 2, "contrôle": 1})
        self.assertEqual(report["shortfall"], 0)
        self.assertEqual(report["status"], "within_model")
        self.assertEqual(len(report["placements"]), 10)
        self.assertEqual(len(report["groups"]), 4)
        self.assertEqual(len(points(report["grid"], "F")), 10)
        self.assertIn("10 objets", furniture.render(report))
        # L'ordre des clés JSON ne définit ni les relations de support ni le tirage.
        self.assertEqual(furniture.audit(json.loads(json.dumps(data, sort_keys=True))), report)

    def test_invariants_over_seeds(self):
        spec = lodge()
        layouts = set()
        for seed in range(25):
            spec["seed"] = seed
            result = furniture.audit(spec)
            self.assertTrue(result["feasible"])
            layouts.add(tuple(result["grid"]))
            records = {p["id"]: p for p in result["placements"]}
            self.assertEqual(len(records), len(result["placements"]))
            occupied, top = set(), set()
            for p in records.values():
                cells = set(map(tuple, p["cells"]))
                self.assertIn(tuple(p["at"]), cells)
                self.assertTrue(cells <= points(spec["grid"], "."))
                if p["on"]:
                    parent = records[p["on"]]
                    self.assertIsNone(parent["on"])
                    self.assertEqual(p["group"], parent["group"])
                    self.assertTrue(cells <= set(map(tuple, parent["cells"])))
                    self.assertFalse(top & cells)
                    top |= cells
                else:
                    self.assertFalse(occupied & cells)
                    occupied |= cells
            self.assertEqual(occupied, points(result["grid"], "F"))
            uses = [tuple(g["use"]) for g in result["groups"]]
            self.assertTrue(points(spec["grid"], "D=") | set(uses) <= walks(spec["grid"], occupied))
            for a, b in combinations(uses, 2):
                self.assertGreaterEqual(abs(a[0]-b[0])+abs(a[1]-b[1]), spec["min_gap"])
            for g in result["groups"]:
                x, y = g["at"]
                dx, dy = DIRS[g["yaw_deg"]//90]
                recipe = spec["recipes"][g["recipe"]]
                ux = recipe.get("use_x", 0)
                self.assertEqual(g["use"], [x+dx+ux*dy, y+dy-ux*dx])
                for bx, by in records[g["id"]+".base"]["cells"]:
                    self.assertEqual(spec["grid"][by-dy][bx-dx], "#")
        self.assertGreater(len(layouts), 1)

    def test_quarter_turn_and_rotated_accessory(self):
        spec = small(["######", "#...##", "D...##", "######"])
        recipe = spec["recipes"]["table"]
        recipe.update(rotations=[90], wall=True, use_x=1)
        recipe["props"]["base"]["size"] = [2, 2]
        recipe["props"]["pince"] = dict(kind="pince", on="base", at=[1, 0], size=[2, 1], yaw_deg=270)
        result = furniture.audit(spec)
        parent, child = result["placements"]
        self.assertEqual(parent["at"], [2, 1])
        self.assertEqual(result["groups"][0]["use"], [1, 2])
        self.assertEqual(child["on"], parent["id"])
        self.assertEqual(child["cells"], [[2, 2], [3, 2]])
        self.assertEqual(child["yaw_deg"], 0)

    def test_partial_wall(self):
        p = small(["##.#", "D..#", "#..#"])
        r = p["recipes"]["table"]
        r.update(wall=True, rotations=[0])
        r["props"]["base"]["size"] = [2, 1]
        self.assertFalse(furniture.audit(p)["feasible"])

    def test_inaccessible_after_installation(self):
        for rows in (["D..D"], ["D..="], [".D", ".#"]):
            p = small(rows)
            if len(rows) == 2:
                p["recipes"]["table"]["rotations"] = [0]
            result = furniture.audit(p)
            self.assertEqual(result["issues"][0]["code"], "NO_FURNITURE")
            self.assertFalse(result["feasible"])
            self.assertTrue(result["complete"])
            self.assertGreater(result["rejected"]["access"], 0)
            self.assertEqual(result["placements"], [])
            self.assertEqual(result["grid"], rows)

    def test_disconnected_door_or_lane_no_wrapping(self):
        for grid in (["##D", "D##"], ["D#="], ["D#", "#="]):
            r = furniture.audit(small(grid))
            self.assertEqual(r["issues"][0]["code"], "FURNITURE_ACCESS")
            self.assertEqual(r["states"], 0)

    def test_no_service_in_reserved_lane(self):
        p = small(["#.#", "D=D"])
        self.assertFalse(furniture.audit(p)["feasible"])
        p["recipes"]["table"]["quota"] = [0, 1, 1]
        result = furniture.audit(p)
        self.assertTrue(result["feasible"])
        self.assertEqual(result["shortfall"], 1)
        self.assertFalse(result["issues"])

    def test_capacity_and_target(self):
        p = small(["D..", "..."], (1, 1, 2), total=[2, 2, 3])
        self.assertEqual(furniture.audit(p)["counts"]["table"], 2)
        p["total"] = [3, 3, 3]
        self.assertFalse(furniture.audit(p)["feasible"])
        p["total"] = [0, 0, 2]
        self.assertEqual(furniture.audit(p)["counts"]["table"], 1)

    def test_global_count_includes_supported_objects(self):
        p = lodge()
        p.update(total=[8, 8, 8])
        result = furniture.audit(p)
        self.assertEqual(len(result["placements"]), 8)
        self.assertEqual(result["counts"]["rangement"], 1)
        self.assertEqual(result["shortfall"], 1)

    def test_budget_is_unknown_not_impossible(self):
        r = furniture.audit(dict(lodge(), max_states=2))
        self.assertEqual(r["issues"][0]["code"], "SEARCH_LIMIT")
        self.assertIsNone(r["feasible"])
        self.assertFalse(r["complete"])
        self.assertEqual(r["states"], 2)
        self.assertEqual(r["groups"], [])
        self.assertIn("inconnue", furniture.render(r))

    def test_random_small_rooms_match_independent_search(self):
        rng = Random(42)
        for _ in range(100):
            grid = ["".join(rng.choices("...#=", k=4)) for _ in range(3)]
            grid[0] = "D"+grid[0][1:]
            gap = rng.randint(1, 4)
            expected = exhaustive(grid, gap)
            result = furniture.audit(small(grid, (2, 2, 2), min_gap=gap))
            self.assertIs(result["feasible"], expected, (grid, gap))

    def test_malformed_plans(self):
        bad = [None, {}, [], dict(lodge(), grid=[]), dict(lodge(), grid=["#D", "."]),
               dict(lodge(), grid=[".#"]), dict(lodge(), grid=["D?"]),
               dict(lodge(), grid=[None]), dict(lodge(), grid=["D"*129]),
               dict(lodge(), grid=["D" * 64] * 65), dict(lodge(), max_states=True),
               dict(lodge(), seed=-1), dict(lodge(), total=[2, 1, 3]),
               dict(lodge(), min_gap=0), dict(lodge(), recipes=[{}]),
               dict(lodge(), recipes={"a": []}), dict(lodge(), extra=True)]
        for p in bad:
            with self.assertRaises(ValueError):
                furniture.audit(p)

    def test_malformed_recipes(self):
        for update in (dict(wall=1), dict(use_x=3), dict(rotations=[90, 90]),
                       dict(rotations=[0.0]), dict(rotations=[45]), dict(quota=[0, False, 2]),
                       dict(quota=[1, 3, 2]), dict(props=[]), dict(props={"base": None})):
            p = lodge()
            p["recipes"]["entretien"].update(update)
            with self.assertRaises(ValueError):
                furniture.audit(p)
        for item, update in (("base", dict(on="étau")), ("base", dict(at=[1, 1])),
                             ("base", dict(yaw_deg=90)), ("étau", dict(at=[3, 0])),
                             ("étau", dict(at=[1, 0])), ("étau", dict(on="étau")),
                             ("étau", dict(on=[])), ("étau", dict(on="inconnu")),
                             ("étau", dict(on="outil")), ("caisse", dict(at=[1, 1])),
                             ("caisse", dict(at=[0, 0])), ("base", dict(kind=[])),
                             ("base", dict(size=[1, -1])), ("base", dict(size=[1, True]))):
            p = lodge()
            p["recipes"]["entretien"]["props"][item].update(update)
            with self.assertRaises(ValueError, msg=(item, update)):
                furniture.audit(p)

    def test_cli(self):
        cases = [(lodge(), 0), (small(["D..D"]), 1), (dict(lodge(), grid="D."), 2)]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "poste.json"
            for data, code in cases:
                path.write_text(json.dumps(data), encoding="utf-8")
                p = subprocess.run([sys.executable, str(SKILL / "scripts/furniture.py"), str(path), "--json"],
                                   capture_output=True, encoding="utf-8")
                self.assertEqual(p.returncode, code, p.stderr)
                if code != 2:
                    self.assertEqual(json.loads(p.stdout), furniture.audit(data))
                else:
                    self.assertNotIn("Traceback", p.stderr)
