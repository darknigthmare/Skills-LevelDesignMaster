import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import defenders
import sightlines


def example():
    return json.loads((SKILL / "assets" / "defenders.json").read_text(encoding="utf-8"))


def single():
    return dict(name="Quai", grid=["D===D", "==.=="], route=[[x, 0] for x in range(5)],
                budget=2, safe_steps=1, min_spacing=1, max_pressure=2,
                roles=dict(veille=dict(count=[1, 1, 1], cost=1, weight=1, range=math.sqrt(2),
                                       fov_deg=90, facings=[270], first_pct=[25, 25])))


def oracle(p):
    # Oracle indépendant pour deux rôles fixes sur un sol ouvert, cônes de 360 degrés.
    cells = [(x, y) for x in range(5) for y in (1, 2)]
    candidates = []
    for role, rule in p["roles"].items():
        for cell in cells:
            seen = {i for i, point in enumerate(p["route"]) if math.dist(point, cell) <= rule["range"]}
            if seen and min(seen) >= p["safe_steps"]:
                candidates.append((role, cell, seen))

    def conflict(u, v):
        lo = [c-.5 for c in v[1]]
        hi = [c+.5 for c in v[1]]
        return (math.dist(u[1], v[1]) < p["min_spacing"]
                or abs(min(u[2]) - min(v[2])) < p["min_first_gap"]
                or any(sightlines.entry(u[1], p["route"][t], [lo, hi]) is not None for t in u[2]))

    best = None
    for n in (1, 2, 3):
        for group in itertools.combinations(candidates, n):
            counts = {k: sum(z[0] == k for z in group) for k in p["roles"]}
            if counts["veille"] > 2 or counts["relève"] > 1:
                continue
            if sum(p["roles"][k]["cost"]*c for k, c in counts.items()) > p["budget"]:
                continue
            pressure = [sum(p["roles"][k]["weight"] for k, cell, seen in group if t in seen)
                        for t in range(len(p["route"]))]
            if max(pressure) > p["max_pressure"] or sum(v > 0 for v in pressure) < p["min_exposed"]:
                continue
            if any(conflict(a, b) for a, b in itertools.permutations(group, 2)):
                continue
            loss = sum(abs(c-1) for c in counts.values())
            best = loss if best is None else min(loss, best)
    return best


class Defenders(unittest.TestCase):
    def test_depot(self):
        p = example()
        r = defenders.audit(p)
        self.assertEqual((r["solved"], r["complete"], r["issues"]), (True, True, []))
        self.assertEqual((r["first_danger"], r["cost"], r["peak_pressure"], r["deviation"]), (5, 5, 3, 0))
        self.assertEqual(r["pressure"], [0]*5+[1]*6+[3, 2, 2, 0, 0, 0])
        self.assertEqual([(x["at"], x["yaw_deg"]) for x in r["placements"]], [([8, 10], 270), ([10, 4], 45)])
        p["roles"] = dict(reversed(list(p["roles"].items())))
        self.assertEqual(r, defenders.audit(p))
        self.assertIn("garde-1", defenders.render(r))

    def test_decor_changes_solution(self):
        p = example()
        p["grid"][10] = "#.......F.......#"
        r = defenders.audit(p)
        self.assertTrue(r["solved"])
        self.assertNotIn([8, 10], [x["at"] for x in r["placements"]])

    def test_no_peak_overlap(self):
        r = defenders.audit(dict(example(), max_pressure=2))
        self.assertEqual((r["peak_pressure"], r["cost"]), (2, 5))
        a, b = r["placements"]
        self.assertTrue(set(a["visible_steps"]).isdisjoint(b["visible_steps"]))
        self.assertGreater(r["rejected"]["pressure"], 0)

    def test_turn_and_straight(self):
        for path in ([[x, 6] for x in range(17)], [[x, 6] for x in range(9)]+[[8, y] for y in range(7, 13)]):
            grid = [["#" if x in (0, 16) or y in (0, 12) else "." for x in range(17)] for y in range(13)]
            for i, (x, y) in enumerate(path):
                grid[y][x] = "D" if i in (0, len(path)-1) else "="
            p = dict(example(), route=path, grid=["".join(row) for row in grid])
            r = defenders.audit(p)
            self.assertEqual((r["deviation"], len(r["placements"])), (0, 2))
            self.assertFalse(any(r["pressure"][:3]))
            self.assertGreaterEqual(r["placements"][1]["first_step"]-r["first_danger"], 3)
            for pose in r["placements"]:
                self.assertNotIn(pose["at"], path)

    def test_boundaries_and_blindness(self):
        p = single()
        self.assertEqual(defenders.audit(p)["placements"][0]["visible_steps"], [1, 2, 3])
        r = p["roles"]["veille"]
        r["hold_steps"] = 3
        r["facings"] = [269]
        self.assertIn("hold", defenders.audit(p)["rejected"])
        r["facings"] = [90]
        self.assertFalse(defenders.audit(p)["solved"])
        r.update(facings=[270], fov_deg=89, hold_steps=1)
        self.assertIn("window", defenders.audit(p)["rejected"])
        r.update(fov_deg=90, range=1)
        self.assertFalse(defenders.audit(p)["solved"])

    def test_corner_masks_and_occupied_corridors(self):
        p = single()
        p["roles"]["veille"].update(facings=[225], fov_deg=1)
        self.assertTrue(defenders.audit(p)["solved"])
        for row in ("=F.==", "=#.==", "==D==", "=====", "==F=="):
            self.assertFalse(defenders.audit(dict(p, grid=["D===D", row]))["solved"])
        p["grid"] = ["D...D"]
        self.assertEqual(defenders.audit(p)["spots"]["veille"], 0)

    def test_ray_intersections(self):
        for start, end in itertools.product(itertools.product(range(4), repeat=2), repeat=2):
            expected = {c for c in itertools.product(range(4), repeat=2)
                        if sightlines.entry(start, end, [[x-.5 for x in c], [x+.5 for x in c]]) is not None}
            self.assertEqual(set(defenders.ray(start, end)), expected-{start})

    def test_friendly_obstruction(self):
        p = single()
        p["grid"].append("==.==")
        p["roles"]["veille"].update(range=2, fov_deg=1, first_pct=[0, 100], count=[2, 2, 2])
        r = defenders.audit(p)
        self.assertEqual(r["issues"][0]["code"], "NO_DEFENSE")
        self.assertIn("ally", r["rejected"])

    def test_spacing_stagger_quota_and_coverage(self):
        p = dict(single(), grid=["D===D", "=.=.="], min_exposed=2)
        p["roles"]["veille"].update(range=1, count=[0, 1, 2], first_pct=[0, 100])
        r = defenders.audit(p)
        self.assertEqual((r["counts"]["veille"], r["deviation"]), (2, 1))
        self.assertIn("spacing", defenders.audit(dict(p, min_spacing=3))["rejected"])
        self.assertIn("gap", defenders.audit(dict(p, min_first_gap=3))["rejected"])
        self.assertTrue(defenders.audit(dict(p, min_spacing=2, min_first_gap=2))["solved"])
        p["roles"]["veille"]["count"] = [1, 2, 2]
        r = defenders.audit(dict(p, min_exposed=1, budget=1))
        self.assertEqual((r["counts"]["veille"], r["deviation"]), (1, 1))

    def test_impossible_or_incomplete(self):
        p = example()
        for change, cause in ((dict(budget=4), "Coût minimal 5"), (dict(max_pressure=1), "pression"),
                              (dict(safe_steps=17), "étapes")):
            r = defenders.audit(dict(p, **change))
            self.assertEqual((r["complete"], r["solved"]), (True, False))
            self.assertIn(cause, r["issues"][0]["detail"])
            self.assertEqual(r["issues"][0]["code"], "NO_DEFENSE")
        r = defenders.audit(dict(p, max_states=4))
        self.assertEqual(r["issues"][0]["code"], "DEFENDER_LIMIT")
        self.assertEqual((r["complete"], r["placements"], r["states"]), (False, [], 4))
        self.assertEqual((r["peak_pressure"], r["first_danger"], r["cost"]), (0, None, 0))

    def test_against_exhaustive_oracle(self):
        rng = random.Random(717)
        for _ in range(50):
            p = dict(single(), grid=["D===D", ".....", "....."], budget=rng.randrange(1, 5),
                     max_pressure=rng.randrange(1, 4), min_spacing=rng.randrange(1, 4),
                     min_first_gap=rng.randrange(3), min_exposed=rng.randrange(1, 5))
            p["roles"]["veille"].update(fov_deg=360, first_pct=[0, 100], count=[0, 1, 2],
                                        range=rng.choice([1, math.sqrt(2), 2, 3]))
            p["roles"]["relève"] = dict(p["roles"]["veille"], count=[0, 1, 1], weight=2, cost=2,
                                       range=rng.choice([1, math.sqrt(2), 2]))
            r = defenders.audit(p)
            self.assertTrue(r["complete"])
            self.assertEqual(r["deviation"], oracle(p), p)

    def test_invalid(self):
        for change in (dict(grid=["D.=FZ"]), dict(grid=["D===D", "."]), dict(grid=[False]), dict(route=[]),
                       dict(route=[[0, 0], [1, 1]]), dict(route=[[0, 0], [-1, 0]]),
                       dict(route=[[False, 0], [1, 0]]), dict(grid=["D#==D"]), dict(name="   "),
                       dict(safe_steps=0), dict(budget=True), dict(max_pressure=-1), dict(min_spacing=0),
                       dict(roles={}), dict(max_states=0), dict(limit=1)):
            with self.assertRaises(ValueError):
                defenders.audit(dict(single(), **change))
        for change in (dict(count=[1, 0, 2]), dict(count=[True, 1, 2]), dict(first_pct=[0, 101]),
                       dict(first_pct=[55, 54]), dict(fov_deg=0), dict(weight=0), dict(cost=0),
                       dict(facings=[45, 45]), dict(facings=[360]), dict(range=float("inf"))):
            p = single()
            p["roles"]["veille"].update(change)
            with self.assertRaises(ValueError):
                defenders.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"garde.json"
            for obj, code in ((example(), 0), (dict(example(), budget=4), 1), ({}, 2)):
                path.write_text(json.dumps(obj), encoding="utf-8")
                proc = subprocess.run([sys.executable, str(SKILL/"scripts"/"defenders.py"), str(path), "--json"],
                                      capture_output=True, encoding="utf-8")
                self.assertEqual(proc.returncode, code)
                if code != 2:
                    self.assertEqual(json.loads(proc.stdout), defenders.audit(obj))
                else:
                    self.assertIn("Entrée invalide", proc.stderr)
