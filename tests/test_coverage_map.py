import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import compare_coverage
import coverage_map


def sample(key):
    return json.loads((SKILL / "assets" / (key + ".json")).read_text(encoding="utf-8"))


def line():
    return dict(name="Couloir", unit="u", step=1, origin=[0, 0], speed=1, moves=4, rows=["....."],
                starts={"entrée": [0, 0]}, groups={"dépôt": {"within_s": 2, "sites": {"A": [4, 0]}}})


def result(p):
    return coverage_map.audit(p, include_times=True)["groups"]["dépôt"]


class Coverage(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Exporteur JavaScript facultatif")
    def test_js_sampling(self):
        js = """
        import {sampleGround} from './assets/sample-ground.mjs';
        import assert from 'node:assert/strict';
        import {readFileSync} from 'node:fs';
        const fixture = JSON.parse(readFileSync('assets/coverage.json', 'utf8'));
        const data = {...fixture, width:17, height:7,
          canStand:(x,y)=>x%4===0 || y%3===0};
        const plan = JSON.parse(sampleGround(data));
        assert.deepEqual(plan, fixture);
        assert.throws(()=>sampleGround({...data, canStand:async()=>false}), TypeError);
        assert.throws(()=>sampleGround({...data, width:200001}), RangeError);
        assert.throws(()=>sampleGround({...data, step:Infinity}), TypeError);
        console.log(JSON.stringify(plan));
        """
        p = subprocess.run(["node", "--input-type=module", "-e", js], cwd=SKILL,
                           capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(coverage_map.audit(json.loads(p.stdout))["issues"])

    def test_examples(self):
        old = coverage_map.audit(sample("coverage-before"))
        new = coverage_map.audit(sample("coverage"))
        self.assertEqual(old["issues"][0]["code"], "SPARSE")
        self.assertEqual(new["issues"], [])
        self.assertEqual(new["cells"], 71)
        self.assertEqual(old["groups"]["Ravitaillement"]["covered"], 43)
        self.assertEqual(new["groups"]["Ravitaillement"]["covered"], 47)

    def test_continuous_units_and_negative_origin(self):
        p = line()
        p.update(step=.5, speed=.25, origin=[-2, -3], starts={"porte": [-2, -3]})
        p["groups"]["dépôt"]["sites"]["A"] = [0, -3]
        group = result(p)
        self.assertEqual(group["times"], [8, 6, 4, 2, 0])
        self.assertEqual(group["farthest_at"], [-2, -3])
        self.assertEqual((group["p50_s"], group["p90_s"]), (4, 8))
        self.assertEqual(group["coverage_pct"], 40)

    def test_radius_and_distinct_sites(self):
        p = line()
        p["groups"]["dépôt"].update(radius=2, sites={"A": [4, 0], "B": [3, 0]}, max_near_start=1)
        group = result(p)
        self.assertEqual(group["times"], [1, 0, 0, 0, 0])
        self.assertEqual(group["starts"]["entrée"]["seconds"], {"A": 2, "B": 1})
        self.assertEqual(coverage_map.audit(p)["issues"][0]["code"], "STACKED")

    def test_islands_and_no_diagonal_corner_cutting(self):
        p = line()
        p.update(moves=8, rows=[".#.", "#.."])
        p["groups"]["dépôt"]["sites"]["A"] = [1, 1]
        g = result(p)
        self.assertEqual(g["unreachable"], 1)
        self.assertEqual(g["coverage_pct"], 75)
        self.assertEqual(g["bands"][0], "X#1")
        self.assertIsNone(g["starts"]["entrée"]["seconds"]["A"])
        self.assertEqual(coverage_map.audit(p)["issues"][0]["code"], "CUT_OFF")

    def test_eight_directions_use_diagonal_length(self):
        p = line()
        p.update(moves=8, rows=["...", "..."])
        p["groups"]["dépôt"]["sites"]["A"] = [2, 1]
        self.assertAlmostEqual(result(p)["times"][0], 1+math.sqrt(2))
        p["moves"] = 4
        self.assertEqual(result(p)["times"][0], 3)

    def test_detour_around_building(self):
        p = line()
        p.update(moves=8, rows=["..#..", "..#..", "....."])
        g = result(p)
        self.assertAlmostEqual(g["times"][0], 4+2*math.sqrt(2))
        self.assertEqual(g["bands"][0][2], "#")

    def test_no_site(self):
        p = line()
        p["groups"]["dépôt"]["sites"] = {}
        g = result(p)
        self.assertEqual(g["coverage_pct"], 0)
        self.assertEqual(g["unreachable"], 5)
        self.assertIsNone(g["p90_s"])
        self.assertIsNone(g["farthest_at"])
        self.assertEqual(coverage_map.audit(p)["issues"][0]["code"], "EMPTY")
        json.dumps(g, allow_nan=False)

    def test_bad_inputs(self):
        for bad in (dict(moves=5), dict(moves=True), dict(step=0), dict(speed=math.nan),
                    dict(rows=[".", ".#"]), dict(rows=["....X"]), dict(rows=["#...."]),
                    dict(starts={"a": [0.01, 0]}), dict(starts={}), dict(rows=["."*200001])):
            with self.subTest(key=next(iter(bad))), self.assertRaises(ValueError):
                coverage_map.audit(dict(line(), **bad))
        for bad in (dict(radius=-1), dict(min_pct=101), dict(max_near_start=True), dict(within_s=0),
                    dict(sites={"a": [8, 0]}), dict(sites={"a": [0, False]})):
            p = line()
            p["groups"]["dépôt"].update(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                coverage_map.audit(p)

    def test_random_obstacle_grids_against_flood_fill(self):
        rng = random.Random(1837)
        for _ in range(60):
            p = line()
            open_cells = {i for i in range(30) if rng.random() < .72} | {0, 8, 29}
            p["rows"] = ["".join("." if j*6+i in open_cells else "#" for i in range(6))
                         for j in range(5)]
            p["groups"]["dépôt"]["sites"] = {"A": [2, 1], "B": [5, 4]}
            steps, layer, visited = 0, {8, 29}, {}
            while layer:
                visited.update({i: steps for i in layer})
                steps += 1
                layer = {j for j in open_cells - visited.keys() if any(
                    abs(i%6-j%6) + abs(i//6-j//6) == 1 for i in layer)}
            self.assertEqual(result(p)["times"], [visited.get(i) for i in range(30)])


class Compare(unittest.TestCase):
    def test_moving_a_site_does_not_hide_locally_slower_access(self):
        p = line()
        q = deepcopy(p)
        q["groups"]["dépôt"]["sites"]["A"] = [2, 0]
        r = compare_coverage.compare(p, q, "dépôt")
        self.assertEqual(r["changes"]["faster"], 3)
        self.assertEqual(r["changes"]["slower"], 1)
        self.assertEqual(r["changes"]["same"], 1)
        self.assertEqual(r["worst"]["at"], [4, 0])
        self.assertEqual(r["delta_points"], 40)

    def test_disconnect_distinguished_from_delay(self):
        p = dict(line(), rows=["..#.."])
        q = deepcopy(p)
        q["groups"]["dépôt"]["sites"] = {"B": [0, 0]}
        r = compare_coverage.compare(p, q, "dépôt")
        self.assertEqual(r["changes"]["lost"], 2)
        self.assertEqual(r["changes"]["gained"], 2)
        self.assertIsNone(r["worst"])
        self.assertEqual(len(r["moved"]), 2)

    def test_reject_incomparable(self):
        for change in (dict(rows=["..#.."]), dict(speed=2), dict(unit="m"), dict(moves=8)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare_coverage.compare(line(), dict(line(), **change), "dépôt")
        for field in ("radius", "within_s", "min_pct"):
            p = line()
            p["groups"]["dépôt"][field] = 4
            with self.assertRaises(ValueError):
                compare_coverage.compare(p, line(), "dépôt")

    def test_escape_report(self):
        p = line()
        p["name"] = "</script><script>alert('a')</script>"
        data = compare_coverage.compare(p, p, "dépôt")
        html = compare_coverage.page(data, "</script><img src=x>")
        self.assertNotIn("><img src=x", html)
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("__REPORT_DATA__", html)
        self.assertEqual(html.count("<script"), 2)

    def test_cli_and_safe_output(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "comparaison.html"
            for name, code in (("coverage", 0), ("coverage-before", 1), ("runs", 2)):
                proc = subprocess.run([sys.executable, "scripts/coverage_map.py", f"assets/{name}.json",
                                       "--json"], cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(proc.returncode, code, proc.stderr)
                if code < 2:
                    self.assertIn("groups", json.loads(proc.stdout))
            cmd = [sys.executable, "scripts/compare_coverage.py", "assets/coverage-before.json",
                   "assets/coverage.json", "--group", "Ravitaillement", "--html", str(out), "--json"]
            first = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(len(json.loads(first.stdout)["moved"]), 2)
            self.assertTrue(out.read_text(encoding="utf-8").startswith("<!doctype html>"))
            self.assertEqual(subprocess.run(cmd, cwd=SKILL, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
