import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import gates


def example():
    return json.loads((SKILL / "assets" / "gates.json").read_text(encoding="utf-8"))


def gate(key, x):
    return dict(id=key, a=[x, -5], b=[x, 5], min_leg=0)


def trace(*points):
    return dict(name="Essai", unit="m", max_speed=100, max_sample_ms=1000,
                gates=[gate("A", 0), gate("B", 8)],
                samples=[[i*1000, *point] for i, point in enumerate(points)])


def codes(r):
    return {i["code"] for i in r["issues"]}


class Gates(unittest.TestCase):
    def test_interpolated_complete_lap(self):
        r = gates.audit(example())
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["observed"], ["ligne", "silo", "digue", "grue", "ligne"])
        self.assertEqual([x["segment"] for x in r["crossings"]], [0, 4, 7, 10, 13])
        self.assertAlmostEqual(r["lap_ms"], 13166+2/3)
        self.assertAlmostEqual(sum(leg["duration_ms"] for leg in r["legs"]), r["lap_ms"])
        self.assertAlmostEqual(r["legs"][0]["distance"], 50+2*200**.5)
        self.assertEqual(r["legs"][-1]["distance"], 70)

    def test_cut_chicane_despite_complete_sequence(self):
        p = example()
        p["samples"][2][2] = 0
        r = gates.audit(p)
        self.assertEqual(r["expected"], r["observed"])
        self.assertEqual(codes(r), {"SHORTCUT"})
        self.assertIsNone(r["lap_ms"])
        self.assertEqual(r["legs"][0]["distance"], 70)
        p["gates"][1]["min_leg"] = 70
        self.assertFalse(gates.audit(p)["issues"])

    def test_two_gates_in_one_interval_and_return_outside(self):
        p = trace((-2, 0, 0), (10, 0, 0), (10, 10, 0), (-2, 10, 0), (-2, 0, 0), (2, 0, 0))
        r = gates.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual(r["observed"], ["A", "B", "A"])
        self.assertEqual(r["legs"][0]["distance"], 8)
        self.assertAlmostEqual(r["legs"][0]["duration_ms"], 1000*2/3)
        p["gates"].reverse()
        self.assertIn("ORDER", codes(gates.audit(p)))

    def test_tangent_then_real_crossing(self):
        p = trace((-1, 0, 0), (0, 0, 0), (-2, 0, 0), (0, 0, 0), (1, 0, 0))
        r = gates.audit(p)
        self.assertEqual(codes(r), {"INCOMPLETE"})
        self.assertEqual(len(r["crossings"]), 1)
        self.assertEqual(r["crossings"][0]["at_ms"], 3000)

    def test_reverse_does_not_count(self):
        r = gates.audit(trace((9, 0, 0), (-1, 0, 0)))
        self.assertEqual(codes(r), {"REVERSE", "INCOMPLETE"})
        self.assertEqual(r["observed"], [])
        self.assertEqual([e["gate"] for e in r["crossings"]], ["B", "A"])

    def test_bridge_and_interpolated_height(self):
        for z, expected in ((2, "forward"), (4, "ambiguous"), (6, None)):
            p = trace((-1, 0, 0), (1, 0, z))
            p["gates"][0]["z_range"] = [-1, 2]
            hits = gates.audit(p)["crossings"]
            self.assertEqual([e["direction"] for e in hits], [expected] if expected else [])

    def test_diagonal_gate_includes_open_interior(self):
        p = trace((-2, 2, 0), (2, -2, 0))
        p["gates"][0].update(a=[-1, -1], b=[1, 1])
        self.assertEqual(gates.audit(p)["observed"], ["A"])
        p["samples"][1][1:3] = [4, 2]
        self.assertFalse(gates.audit(p)["crossings"])

    def test_endpoints_unresolved_boundaries_and_motion_along_plane(self):
        for pair in (((-2, 5, 0), (2, 5, 0)), ((0, 0, 0), (2, 0, 0)),
                     ((-2, 0, 0), (0, 0, 0)), ((0, -6, 0), (0, 6, 0))):
            with self.subTest(pair=pair):
                r = gates.audit(trace(*pair))
                self.assertIn("AMBIGUOUS", codes(r))
                self.assertEqual(len(r["crossings"]), 1)
                self.assertFalse(r["observed"])
        p = trace((0, -7, 0), (0, 7, 14))
        p["gates"][0]["z_range"] = [0, 1]
        self.assertFalse(gates.audit(p)["crossings"])

    def test_simultaneous_contacts_have_no_arbitrary_order(self):
        p = trace((-1, 0, 0), (2, 0, 0))
        p["gates"][1] = gate("B", 0)
        r = gates.audit(p)
        self.assertEqual([e["direction"] for e in r["crossings"]], ["ambiguous"]*2)
        self.assertIn("AMBIGUOUS", codes(r))
        self.assertFalse(r["observed"])

    def test_time_and_speed_thresholds_block_lap(self):
        p = example()
        p["max_speed"] = 30
        self.assertFalse(gates.audit(p)["issues"])
        p.update(max_speed=29, max_sample_ms=999)
        r = gates.audit(p)
        self.assertEqual(codes(r), {"SPEED", "SAMPLE_GAP"})
        self.assertIsNone(r["lap_ms"])

    def test_malformed_and_oversized(self):
        p = example()
        for change in (dict(gates=[]), dict(gates=[gate("x", 1), gate("x", 2)]),
                       dict(gates=[gate("A", 0), dict(gate("B", 8), b=[8, -5])]),
                       dict(gates=[gate("A", 0), dict(gate("B", 8), z_range=[4, 4])]),
                       dict(samples=[[0, 2, 2, 2]]*2), dict(samples=[[0, 0, 0], [1, 1, 1]]),
                       dict(samples=[[0, False, 2, 2], [1, 1, 2, 2]]), dict(unit=" "),
                       dict(max_speed=0), dict(max_sample_ms=1.5),
                       dict(samples=[[0, 1, 2, 3]]*50_001), dict(other=0)):
            with self.assertRaises(ValueError):
                gates.audit(dict(p, **change))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "tour.json"
            cmd = [sys.executable, "scripts/gates.py", str(file)]
            for data, code in ((example(), 0), (trace((-1, 0, 0), (1, 0, 0)), 1), ({}, 2)):
                file.write_text(json.dumps(data), encoding="utf-8-sig")
                run = subprocess.run(cmd+["--json"], cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code < 2:
                    self.assertIn("crossings", json.loads(run.stdout))
            run = subprocess.run(cmd[:-1]+["assets/gates.json"], cwd=SKILL,
                                 capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("Tour de", run.stdout)


if __name__ == "__main__":
    unittest.main()
