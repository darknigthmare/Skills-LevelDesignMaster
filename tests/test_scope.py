import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import scope


def load():
    return json.loads((SKILL / "assets" / "scope.json").read_text(encoding="utf-8"))


def codes(result):
    return [issue["code"] for issue in result["issues"]]


class Scope(unittest.TestCase):
    def test_example(self):
        plan = load()
        result = scope.audit(plan)
        self.assertEqual(plan, load())
        self.assertEqual(codes(result), [])
        self.assertEqual(result["status"], "within_model")
        self.assertEqual(result["allocation_unit"], "s")
        self.assertEqual(result["bounds"], dict(main_min=360, low_min=510, rush_min=540, main_max=660))
        lo, hi = result["minimum"], result["maximum"]
        self.assertEqual((lo["active_s"], lo["low_active_s"], lo["rush_active_s"]), (1380, 1230, 540))
        self.assertEqual(lo["margins"], dict(main_min_s=180, low_min_s=30, rush_min_s=0, main_max_s=120))
        self.assertEqual((hi["distance"], hi["rush_active_s"]), (4476, 600))
        self.assertEqual([p["distance"] for p in lo["phases"]], [972, 2592, 120])
        self.assertEqual([p["rush_distance"] for p in lo["phases"]], [972, 1944, 120])
        self.assertEqual((lo["distance"], lo["rush_distance"]), (3684, 3036))
        self.assertEqual(hi["margins"]["main_max_s"], 0)

    def test_distance_weights_and_scaling(self):
        plan = dict(load(), distribution="distance")
        result = scope.audit(plan)
        self.assertEqual(result["allocation_unit"], "m")
        lo = result["minimum"]
        a, b, fixed = lo["phases"]
        self.assertAlmostEqual(a["distance"] / b["distance"], 1.5)
        self.assertAlmostEqual(a["travel_s"] / b["travel_s"], 6)
        self.assertAlmostEqual(lo["distance"], lo["allocation"] + 120)
        self.assertEqual(fixed["distance"], 120)
        self.assertAlmostEqual(lo["rush_active_s"], 540)
        for p in plan["phases"][:2]:
            p["weight"] *= 7
        self.assertEqual(scope.audit(plan), result)

    def test_low_drives_minimum(self):
        plan = load()
        plan["targets"]["rush_min_s"] = 0
        lo = scope.audit(plan)["minimum"]
        self.assertEqual(lo["allocation"], 510)
        self.assertEqual(lo["margins"]["low_min_s"], 0)
        self.assertEqual(lo["margins"]["main_min_s"], 150)

    def test_shortcut_reverses_feasibility(self):
        plan = load()
        plan["phases"][1]["rush_fraction"] = 0
        report = scope.audit(plan)
        self.assertEqual(codes(report), ["RUSH_SHORT"])
        self.assertEqual(report["status"], "review")
        self.assertLess(report["minimum"]["margins"]["main_max_s"], 0)
        self.assertEqual(report["maximum"]["margins"]["rush_min_s"], -72)
        self.assertEqual(report["maximum"]["phases"][1]["rush_active_s"], 90)

    def test_unavoidable_fast_deficit(self):
        plan = load()
        for p in plan["phases"][:2]:
            p["rush_fraction"] = 0
        report = scope.audit(plan)
        self.assertEqual(codes(report), ["RUSH_SHORT"])
        self.assertIsNone(report["minimum"])
        self.assertIsNone(report["bounds"]["rush_min"])
        plan["targets"]["rush_min_s"] = 270
        self.assertFalse(scope.audit(plan)["issues"])

    def test_low_impossible_despite_normal_time(self):
        plan = load()
        plan["phases"][1]["low_play_s"] = 0
        result = scope.audit(plan)
        self.assertEqual(codes(result), ["LOW_SHORT"])
        self.assertEqual(result["maximum"]["margins"]["low_min_s"], -120)
        self.assertEqual(result["minimum"]["margins"]["main_max_s"], -120)

    def test_fixed_only(self):
        plan = load()
        for phase, d in zip(plan["phases"], [972, 2592]):
            del phase["weight"]
            phase["distance"] = d
        report = scope.audit(plan)
        self.assertFalse(report["issues"])
        self.assertEqual(report["minimum"], report["maximum"])
        self.assertEqual(report["minimum"]["allocation"], 0)
        plan["phases"][0]["distance"] = 0
        report = scope.audit(plan)
        self.assertIsNone(report["minimum"])
        self.assertEqual(codes(report), ["MAIN_SHORT", "LOW_SHORT", "RUSH_SHORT"])
        self.assertEqual(report["maximum"]["distance"], 2712)

    def test_oversized_fixed_portion(self):
        plan = load()
        plan["phases"][-1]["distance"] = 1800
        report = scope.audit(plan)
        self.assertEqual(codes(report), ["MAIN_TOO_LONG"])
        self.assertIsNone(report["maximum"])
        self.assertEqual(report["base"]["margins"]["main_max_s"], -180)

    def test_invalid_inputs(self):
        for args in ({"distribution": "length"}, {"phases": []}, {"targets": {}}, {"wait_s": 50}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                scope.audit(dict(load(), **args))
        for args in ({"weight": 0}, {"distance": 1}, {"speed": True}, {"play_s": float("inf")},
                     {"rush_speed": 1}, {"rush_fraction": 1.1}, {"rush_fraction": -1},
                     {"low_play_s": 301}, {"rush_play_s": 301}, {"low_play_s": -1},
                     {"weight": float("nan")}, {"name": load()["phases"][1]["name"]}):
            plan = load()
            plan["phases"][0].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                scope.audit(plan)

    def test_cli(self):
        plan = load()
        plan["targets"]["rush_min_s"] = 620
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope.json"
            for data, status in ((json.dumps(load()), 0), (json.dumps(plan), 1), ('{"x":0,"x":1}', 2)):
                path.write_text(data, encoding="utf-8-sig")
                cmd = [sys.executable, "scripts/scope.py", str(path), "--json"]
                result = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, status, result.stderr)
                if status < 2:
                    self.assertEqual(json.loads(result.stdout), scope.audit(json.loads(data)))
                else:
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
