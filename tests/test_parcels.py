from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import parcels


def fixture():
    return json.loads((SKILL / "assets/parcels.json").read_text(encoding="utf-8"))


def hut(door, at=None):
    spec = dict(size=[1, 1], entrances=[door])
    if at is not None:
        spec["at"] = at
    return spec


def small():
    return dict(name="Îlot", rows=["S==", "..#"], build={"A": hut([0, -1], [0, 1])},
                expand={"B": hut([0, -1], [1, 1])})


class Parcels(unittest.TestCase):
    def test_asset_backtracks_and_rotates(self):
        plan = fixture()
        saved = deepcopy(plan)
        r = parcels.audit(plan)
        self.assertEqual(plan, saved)
        self.assertEqual(r, parcels.audit(plan))
        self.assertEqual(r["status"], "within_model")
        self.assertTrue(r["expandable"])
        self.assertEqual(r["first"]["buildings"]["fournil"]["at"], [1, 1])
        buildings = r["layout"]["buildings"]
        self.assertEqual(buildings["fournil"]["at"], [2, 4])
        self.assertEqual(buildings["fournil"]["rotation"], 180)
        self.assertEqual(buildings["halle"]["size"], [3, 2])
        self.assertEqual(buildings["halle"]["rotation"], 90)
        self.assertEqual(buildings["halle"]["entrances"], [[1, 3], [2, 3]])
        self.assertEqual(r["layout"]["routes"]["embarcadère"][0]["steps"], 5)

    def test_fragmented_reserve(self):
        plan = fixture()
        plan["build"]["fournil"]["at"] = [1, 1]
        r = parcels.audit(plan)
        self.assertEqual(r["buildable_cells"], sum(r["required_cells"].values()))
        self.assertTrue(r["complete"] and r["current_possible"])
        self.assertFalse(r["expandable"])
        self.assertIsNone(r["layout"])
        self.assertEqual(r["issues"][0]["code"], "NO_EXTENSION")

    def test_doors_rotate_around_non_square_footprint(self):
        plan = small()
        plan["rows"] = ["S====", "....=", "....=", "....=", "====="]
        plan["build"]["A"] = dict(size=[2, 1], entrances=[[0, -1], [2, 0]], at=[1, 1], rotations=[270])
        plan["expand"]["B"]["at"] = [3, 1]
        r = parcels.audit(plan)
        self.assertEqual(r["layout"]["buildings"]["A"]["entrances"], [[0, 2], [1, 0]])

    def test_access_before_construction_and_protected_tiles(self):
        for point in ([2, 1], [2, 0]):
            plan = dict(small(), access={"quai": point}, max_steps=1)
            self.assertEqual(parcels.audit(plan)["issues"][0]["code"], "ACCESS")
        for point in ([0, 0], [1, 0], [2, 1], [0, 1]):
            plan = dict(small(), access={"quai": [0, 1]})
            plan["build"]["A"]["at"] = point
            self.assertEqual(parcels.audit(plan)["issues"][0]["code"], "NO_BUILD")

    def test_access_rechecked_after_extension(self):
        plan = dict(small(), rows=["S..=", ".###"], access={"jetée": [3, 0]})
        plan["expand"]["B"] = hut([-1, 0], [1, 0])
        r = parcels.audit(plan)
        self.assertEqual(r["rejected"], {"unreachable": 1})
        self.assertEqual(r["issues"][0]["code"], "NO_EXTENSION")
        plan["rows"][-1] = "...."
        plan["max_steps"] = 3
        plan["expand"]["B"]["at"] = [2, 0]
        self.assertEqual(parcels.audit(plan)["rejected"], {"walk_limit": 1})
        r = parcels.audit(dict(plan, max_steps=5))
        route = r["layout"]["routes"]["jetée"][0]
        self.assertEqual(route["steps"], 5)
        self.assertEqual(route["path"], [[0, 0], [1, 0], [1, 1], [2, 1], [3, 1], [3, 0]])

    def test_all_entrances_required(self):
        plan = small()
        plan["build"]["A"]["entrances"].append([1, 0])
        r = parcels.audit(plan)
        self.assertTrue(r["current_possible"])
        self.assertEqual(r["rejected"], {"entrance_blocked": 1})
        plan["build"]["A"]["entrances"].append([-1, 0])
        self.assertFalse(parcels.audit(plan)["current_possible"])

    def test_multiple_buildings_occupy_distinct_cells(self):
        p = dict(small(), rows=["S===", "...."])
        p["build"]["C"] = hut([0, -1])
        p["expand"]["D"] = hut([0, -1])
        r = parcels.audit(p)
        self.assertEqual(len({tuple(b["at"]) for b in r["layout"]["buildings"].values()}), 4)
        p["expand"]["D"]["at"] = [0, 1]
        self.assertEqual(parcels.audit(p)["issues"][0]["code"], "NO_EXTENSION")

    def test_insufficient_area(self):
        p = small()
        p["rows"][-1] = ".##"
        r = parcels.audit(p)
        self.assertTrue(r["current_possible"])
        self.assertFalse(r["expandable"])
        self.assertEqual(r["issues"][0]["code"], "NO_EXTENSION")
        p["rows"][-1] = "###"
        self.assertEqual(parcels.audit(p)["issues"][0]["code"], "NO_BUILD")

    def test_search_limit_and_exact_boundary(self):
        for plan, expected in ((fixture(), None), (small(), True)):
            r = parcels.audit(dict(plan, max_states=1))
            self.assertIs(r["current_possible"], expected)
            self.assertIsNone(r["expandable"])
            self.assertFalse(r["complete"])
            self.assertEqual(r["issues"][0]["code"], "SEARCH_LIMIT")
        self.assertTrue(parcels.audit(dict(small(), max_states=2))["expandable"])

    def test_independent_exhaustion_on_tiny_maps(self):
        rng = random.Random(37)
        for _ in range(60):
            rows = ["S" + "".join(rng.choices(".#=", k=3))] + [
                "".join(rng.choices("...#=", k=4)) for _ in range(2)]
            free = {complex(x, y) for y, row in enumerate(rows) for x, tile in enumerate(row) if tile == "."}
            floor = {complex(x, y) for y, row in enumerate(rows) for x, tile in enumerate(row) if tile != "#"}
            expected = False
            for a, b in permutations(free, 2):
                reached = {0}
                while True:
                    adjacent = {p+d for p in reached for d in (1, -1, 1j, -1j)}
                    added = (adjacent & floor) - {a, b} - reached
                    if not added:
                        break
                    reached.update(added)
                if {a-1, b-1j} <= reached:
                    expected = True
                    break
            plan = dict(name="Lot", rows=rows, build={"a": hut([-1, 0])}, expand={"b": hut([0, -1])})
            with self.subTest(rows=rows):
                self.assertIs(parcels.audit(plan)["expandable"], expected)

    def test_invalid_inputs(self):
        for args in ({"rows": []}, {"rows": ["S", ".."]}, {"rows": ["S" + "."*64]},
                     {"rows": ["S?"]}, {"rows": ["SS"]}, {"rows": ["."]}, {"max_states": False},
                     {"max_steps": -1}, {"build": {}}, {"access": {"A": [1, 1]}}, {"access": {"C": [3, 0]}}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                parcels.audit(dict(small(), **args))
        for args in ({"size": [0, 1]}, {"entrances": []}, {"entrances": [[0, 0]]}, {"entrances": [[-1, -1]]},
                     {"entrances": [[1, 0], [1, 0]]}, {"rotations": [0, 0]}, {"rotations": [45]},
                     {"rotations": [False]}, {"at": [-1, 0]}, {"at": [0, 1.0]}, {"unknown": 1}):
            p = small()
            p["build"]["A"].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                parcels.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "parcelle.json"
            for data, code in ((fixture(), 0), (dict(small(), max_states=1), 1), ({}, 2)):
                path.write_text(json.dumps(data), encoding="utf-8-sig")
                option = [] if code == 0 else ["--json"]
                p = subprocess.run([sys.executable, "scripts/parcels.py", str(path), *option],
                                   cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(p.returncode, code, p.stderr)
                if code == 0:
                    self.assertIn("180°", p.stdout)
                elif code == 1:
                    self.assertEqual(json.loads(p.stdout), parcels.audit(data))
                else:
                    self.assertIn("Entrée invalide", p.stderr)
                    self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
