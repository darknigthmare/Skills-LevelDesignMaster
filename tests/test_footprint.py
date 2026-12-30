from collections import Counter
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
import footprint


def example():
    return json.loads((SKILL / "assets" / "footprint.json").read_text(encoding="utf-8"))


def route(path, **targets):
    dim = len(path[0])
    thresholds = dict(min_cells=1, max_revisit_pct=100, radius=5, max_local=2)
    thresholds.update(targets)
    return dict(name="Traversée", unit="m", origin=[0]*dim, cell=[10]*dim,
                path=path, decisions={}, targets=thresholds)


def codes(r):
    return {i["code"] for i in r["issues"]}


def grid_walk(rng, dim):
    # Chaque pas de longueur 1 tient dans une seule cellule de cette grille entière.
    size = [rng.randint(2, 6) for _ in range(dim)]
    origin = [rng.randint(-5, 5) for _ in range(dim)]
    path = [[0]*dim]
    visits, previous = Counter(), None
    again = total = 0
    for _ in range(12):
        axis, direction = rng.randrange(dim), rng.choice([-1, 1])
        point = path[-1].copy()
        for _ in range(rng.randint(1, 11)):
            center = point.copy()
            center[axis] += direction/2
            key = tuple(math.floor((x-z)/s) for x, z, s in zip(center, origin, size))
            if key != previous:
                visits[key] += 1
            previous = key
            again += int(visits[key] > 1)
            total += 1
            point[axis] += direction
        path.append(point)
    return dict(route(path), origin=origin, cell=size), total, again, visits


class Footprint(unittest.TestCase):
    def test_example(self):
        r = footprint.audit(example())
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["cells"], 12)
        self.assertAlmostEqual(r["distance"], 720)
        self.assertAlmostEqual(r["extent"], math.hypot(380, 340))
        self.assertEqual(r["revisit_distance"], 0)
        self.assertEqual(len(r["busiest"]), 10)

    def test_reentry_counts_only_after_leaving_not_turning_or_stopping(self):
        p = route([[0, 0], [25, 0], [25, 0], [20, 0], [15, 0], [0, 0]],
                  min_cells=3, min_extent=25, max_revisit_pct=40)
        r = footprint.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual(r["cells"], 3)
        self.assertAlmostEqual(r["revisit_distance"], 20)
        self.assertAlmostEqual(r["revisit_pct"], 40)
        self.assertAlmostEqual(sum(c["distance"] for c in r["busiest"]), 50)
        self.assertEqual({e["cell"][0]: e["entries"] for e in r["busiest"]}, {0: 2, 1: 2, 2: 1})
        p["targets"].update(max_revisit_pct=39, min_cells=4, min_extent=26)
        self.assertEqual(codes(footprint.audit(p)), {"REVISIT", "FEW_CELLS", "EXTENT"})

    def test_diagonal_corners_have_no_phantom_neighbors(self):
        for dim in (2, 3):
            report = footprint.audit(route([[-20]*dim, [0]*dim, [20]*dim]))
            self.assertEqual(report["cells"], 4)
            self.assertEqual({tuple(row["cell"]) for row in report["busiest"]},
                             {(x,)*dim for x in range(-2, 2)})
            for row in report["busiest"]:
                self.assertAlmostEqual(row["distance"], 10*math.sqrt(dim))

    def test_decimal_cell_faces_match_integer_rescaling(self):
        for sign in (-1, 1):
            small = route([[0, sign*.3], [.75, sign*.3], [.75, sign*.3+.05]])
            small["cell"] = [.1, .1]
            large = route([[0, sign*3], [7.5, sign*3], [7.5, sign*3+.5]])
            large["cell"] = [1, 1]
            first, second = footprint.audit(small), footprint.audit(large)
            self.assertEqual(first["cells"], 8)
            self.assertEqual({tuple(c["cell"]) for c in first["busiest"]},
                             {tuple(c["cell"]) for c in second["busiest"]})
            self.assertAlmostEqual(first["distance"]*10, second["distance"])

    def test_depth_keeps_stacked_passages_and_decisions_separate(self):
        p = route([[0, 0, 0], [15, 0, 0], [15, 0, 6], [0, 0, 6]], max_local=1)
        p["cell"] = [10, 10, 5]
        p["decisions"] = {"haut": [0, 0, 6], "bas": [0, 0, 0]}
        r = footprint.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual(r["cells"], 4)
        self.assertEqual(r["revisit_distance"], 0)
        self.assertAlmostEqual(r["distance"], 36)
        self.assertAlmostEqual(r["extent"], math.hypot(15, 6))
        p["targets"]["radius"] = 6
        self.assertEqual(codes(footprint.audit(p)), {"LOCAL_CLUSTER"})

    def test_neighborhood_uses_real_distance_and_includes_center(self):
        p = route([[-10, 0], [10, 0]])
        self.assertEqual(footprint.audit(p)["hot"], dict(center=None, near=[]))
        p["decisions"] = dict(A=[-3, -4], B=[0, 0], C=[3, 4], D=[0, 6])
        r = footprint.audit(p)
        self.assertEqual(r["hot"], dict(center="B", near=["A", "B", "C"]))
        self.assertEqual(codes(r), {"LOCAL_CLUSTER"})

    def test_unit_step_oracle_on_200_random_routes(self):
        rng = random.Random(305)
        for dim in (2, 3):
            for case in range(100):
                plan, total, again, visits = grid_walk(rng, dim)
                r = footprint.audit(plan)
                with self.subTest(case=case, dim=dim):
                    self.assertAlmostEqual(r["distance"], total)
                    self.assertAlmostEqual(r["revisit_distance"], again)
                    self.assertAlmostEqual(r["revisit_pct"], 100*again/total)
                    self.assertEqual(r["cells"], len(visits))
                    for hit in r["busiest"]:
                        self.assertEqual(hit["entries"], visits[tuple(hit["cell"])])

    def test_subdivision_invariance_on_120_oblique_routes(self):
        rng = random.Random(732)
        for dim in (2, 3):
            for case in range(60):
                path = [[rng.randint(-40, 40) for _ in range(dim)] for _ in range(8)]
                split = [path[0]]
                for a, b in zip(path, path[1:]):
                    split.extend([[x+(y-x)/2 for x, y in zip(a, b)], b, b])
                p = dict(route(path), origin=[2]*dim, cell=[7, 5, 9][:dim])
                before, after = footprint.audit(p), footprint.audit(dict(p, path=split))
                with self.subTest(case=case, dim=dim):
                    length = math.fsum(math.dist(a, b) for a, b in zip(path, path[1:]))
                    self.assertAlmostEqual(before["distance"], length)
                    self.assertEqual(before["cells"], after["cells"])
                    for key in ("distance", "extent", "revisit_distance", "revisit_pct"):
                        self.assertAlmostEqual(before[key], after[key])

    def test_input_limits(self):
        p = route([[0, 0], [1, 1]])
        for change in (dict(origin=[0]), dict(cell=[1e-5, 1]), dict(cell=[1, 2, 3]),
                       dict(path=[[1, 1]]*2), dict(path=[[0, 0], [1, 1, 1]]),
                       dict(path=[[0, 0], [1, True]]), dict(path=[[0, 0], [1, math.nan]]),
                       dict(path=[[0, 0], [1, math.inf]]), dict(path=[[0, 0], [1, 1e10+1]]),
                       dict(path=[[0, 0], [2_000_020, 0]]), dict(path=[[0, 0]]*50_001),
                       dict(decisions={"x": [2]}), dict(decisions={str(i): [1, 1] for i in range(1501)})):
            with self.assertRaises(ValueError):
                footprint.audit(dict(p, **change))
        for change in (dict(min_cells=0), dict(max_revisit_pct=101), dict(max_revisit_pct=-1),
                       dict(radius=0), dict(max_local=True), dict(min_extent=-1), dict(extra=1)):
            with self.assertRaises(ValueError):
                footprint.audit(dict(p, targets=dict(p["targets"], **change)))
        long_path = [[0, 0]]*49_999+[[.0001, 0]]
        self.assertEqual(footprint.audit(dict(p, path=long_path, cell=[.0001, .0001]))["cells"], 1)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "empreinte.json"
            cmd = [sys.executable, "scripts/footprint.py", str(file)]
            for data, code in ((example(), 0), (route([[0, 0], [1, 1]], min_cells=2), 1), ({}, 2)):
                file.write_text(json.dumps(data), encoding="utf-8-sig")
                run = subprocess.run(cmd+["--json"], cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code < 2:
                    self.assertIn("busiest", json.loads(run.stdout))
            run = subprocess.run(cmd[:-1]+["assets/footprint.json"], cwd=SKILL,
                                 capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("12 cellules", run.stdout)


if __name__ == "__main__":
    unittest.main()
