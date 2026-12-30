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
import jumps


def example():
    return json.loads((SKILL / "assets" / "jumps.json").read_text(encoding="utf-8"))


def flat():
    return dict(name="Test", unit="u", body=dict(width=1, height=2), min_window_ms=100,
                gravity=20, jumps={"A": dict(takeoff=[0, 5, 0], landing=[6, 12, 0],
                                             speed=6, launch_speed=10)})


def result(p):
    return jumps.audit(p)["jumps"]["A"]


class Jumps(unittest.TestCase):
    def test_examples(self):
        plan = example()
        data = jumps.audit(plan)
        self.assertEqual(data["issues"], [])
        beam = data["jumps"]["Sous la poutre"]
        self.assertAlmostEqual(beam["flight_s"], 1)
        self.assertAlmostEqual(beam["window_ms"], 160.557280900008, places=6)
        self.assertAlmostEqual(beam["witness"]["margin_ms"], beam["window_ms"]/2)
        self.assertGreater(data["jumps"]["Redescendre à gauche"]["flight_s"], 1)

    def test_feasible_but_tight(self):
        plan = example()
        plan["jumps"]["Sous la poutre"]["blocks"]["poutre"][1] = 3.95
        data = jumps.audit(plan)
        self.assertEqual([x["code"] for x in data["issues"]], ["TIMING"])
        self.assertEqual(data["jumps"]["Sous la poutre"]["status"], "tight")

    def test_clearance_below_beam_and_tangent(self):
        p = flat()
        p["jumps"]["A"]["blocks"] = {"barre": [0, 4.49, 12, 6]}
        self.assertEqual(jumps.audit(p)["issues"][0]["code"], "COLLISION")
        p["jumps"]["A"]["blocks"]["barre"][1] = 4.5
        self.assertEqual(result(p)["windows"][0]["takeoff"], [.5, 4.5])

    def test_split_windows_never_added_together(self):
        p = flat()
        p["min_window_ms"] = 220
        p["jumps"]["A"]["blocks"] = {"barre": [5.4, 4.49, 5.6, 6]}
        r = result(p)
        self.assertEqual(len(r["windows"]), 2)
        self.assertEqual(r["status"], "tight")
        self.assertGreater(sum(w["window_ms"] for w in r["windows"]), 220)

    def test_zero_width_exact_jump(self):
        p = flat()
        p["jumps"]["A"]["landing"] = [10, 11, 0]
        r = result(p)
        self.assertEqual(r["status"], "tight")
        self.assertEqual(r["window_ms"], 0)
        self.assertEqual(r["witness"]["takeoff_x"], 4.5)

    def test_height_and_speed_failures(self):
        for change, code in ((dict(landing=[6, 12, 2.51]), "HEIGHT"),
                             (dict(speed=1), "RANGE"), (dict(speed=20), "RANGE"),
                             (dict(run_up=5), "SUPPORT"), (dict(run_out=6), "SUPPORT")):
            plan = flat()
            plan["jumps"]["A"].update(change)
            data = jumps.audit(plan)
            self.assertEqual(data["issues"][0]["code"], code)
            self.assertIsNone(data["jumps"]["A"]["witness"])

    def test_hits_front_of_raised_platform_on_ascent(self):
        plan = flat()
        plan["jumps"]["A"].update(landing=[6, 12, 2.5])
        self.assertIn("socle de réception", result(plan)["blockers"])
        self.assertEqual(result(plan)["status"], "impossible")

    def test_hits_departure_again_when_falling(self):
        plan = flat()
        plan["jumps"]["A"].update(landing=[5, 6, -7.5], speed=3)
        self.assertEqual(result(plan)["blockers"], ["socle de départ"])
        self.assertEqual(result(plan)["status"], "impossible")

    def test_reflection(self):
        plan = flat()
        plan["jumps"]["A"].update(blocks={"tour": [6.8, 4.4, 7.1, 6]})
        expected = result(plan)
        plan["jumps"]["A"].update(takeoff=[-5, 0, 0], landing=[-12, -6, 0],
                                  speed=-6, blocks={"tour": [-7.1, 4.4, -6.8, 6]})
        actual = result(plan)
        self.assertAlmostEqual(actual["window_ms"], expected["window_ms"])
        self.assertAlmostEqual(actual["witness"]["takeoff_x"], -expected["witness"]["takeoff_x"])

    def test_analytic_obstacle_windows_vs_dense_sampling(self):
        rng = random.Random(353)
        for _ in range(50):
            p = flat()
            left, bottom = rng.uniform(0, 10), rng.uniform(-2, 5)
            right, top = left + rng.uniform(.1, 2), bottom + rng.uniform(.1, 3)
            p["jumps"]["A"]["blocks"] = {"test": [left, bottom, right, top]}
            windows = result(p)["windows"]
            for i in range(17):
                x = .5 + i/4
                # Contrôle indépendant par extrema verticaux sur la traversée horizontale.
                t0 = max(0, (left-x-.5)/6)
                t1 = min(1, (right-x+.5)/6)
                height = lambda t: 10*t*(1-t)
                low = min(height(t0), height(t1))
                high = height(min(t1, max(t0, .5)))
                collision = t0 < t1 and low < top and bottom < high+2
                self.assertEqual(any(w["takeoff"][0] <= x <= w["takeoff"][1] for w in windows),
                                 not collision)

    def test_bad_inputs(self):
        for value in (0, math.nan, math.inf, False, [], 1e100):
            with self.assertRaises(ValueError):
                jumps.audit(dict(flat(), gravity=value))
        for change in (dict(landing=[6, 7]), dict(takeoff=[5, 0, 0]), dict(speed=0),
                       dict(speed=-6), dict(run_up=-1), dict(extra=1), dict(blocks={"bad": [1, 2, 0, 1]})):
            p = flat()
            p["jumps"]["A"].update(change)
            with self.assertRaises(ValueError):
                jumps.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "saut.json"
            for data, code in ((flat(), 0), (dict(flat(), min_window_ms=900), 1), ({}, 2)):
                target.write_text(json.dumps(data), encoding="utf-8")
                cmd = [sys.executable, "scripts/jumps.py", str(target), "--json"]
                r = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code != 2:
                    self.assertIn("jumps", json.loads(r.stdout))


if __name__ == "__main__":
    unittest.main()
