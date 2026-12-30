import io
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import racing


def sector(key="s", length=100, cap=100, **kwargs):
    return dict(id=key, length=length, speed_cap=cap, width=5.5, sight=0, **kwargs)


def route():
    return dict(name="Test", loop=False, accel=4, brake=4, lateral_accel=8, reaction_s=1,
                vehicle_width=2, clearance=0.5, entry_speed=0, sectors=[sector()],
                finish={"speed_cap": 0, "sight": 68})


def codes(plan):
    return [issue["code"] for issue in racing.audit(plan)["issues"]]


class RacingTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((SKILL / "assets" / "racing.json").read_text(encoding="utf-8"))

    def test_example_braking_over_two_sectors(self):
        result = racing.audit(self.plan)
        self.assertEqual(result["status"], "within_model")
        self.assertEqual(result["distance"], 1324)
        self.assertAlmostEqual(result["lap_s"], 38.18, places=2)
        self.assertEqual(len(result["braking"]), 3)
        hairpin = result["braking"][-1]
        self.assertEqual(hairpin["target"], "épingle")
        self.assertAlmostEqual(hairpin["brake_distance"], 400 / 3)
        self.assertAlmostEqual(hairpin["required_sight"], 400 / 3 + 36)
        rows = result["sectors"]
        self.assertAlmostEqual(rows[2]["cap"], 30)
        for left, right in zip(rows, rows[1:] + rows[:1]):
            self.assertEqual(left["exit_speed"], right["entry_speed"])

    def test_rotate_start_through_braking_and_acceleration(self):
        initial = racing.audit(self.plan)
        expected = {b["target"]: b["required_sight"] for b in initial["braking"]}
        for _ in self.plan["sectors"]:
            sectors = self.plan["sectors"]
            self.plan["sectors"] = sectors[1:] + sectors[:1]
            result = racing.audit(self.plan)
            self.assertAlmostEqual(initial["lap_s"], result["lap_s"])
            self.assertEqual(result["issues"], [])
            self.assertEqual(len(result["braking"]), len(expected))
            for b in result["braking"]:
                self.assertAlmostEqual(expected[b["target"]], b["required_sight"])

    def test_triangular_profile_and_reaction_during_acceleration(self):
        result = racing.audit(route())
        self.assertEqual(result["lap_s"], 10)
        self.assertEqual(result["sectors"][0]["peak_speed"], 20)
        self.assertEqual(result["braking"][0]["required_sight"], 68)
        self.assertEqual(result["issues"], [])

    def test_cruise_plateau(self):
        plan = route()
        plan["sectors"][0]["speed_cap"] = 10
        result = racing.audit(plan)
        self.assertEqual(result["lap_s"], 12.5)
        self.assertEqual(result["braking"][0]["brake_distance"], 12.5)
        self.assertEqual(result["braking"][0]["required_sight"], 22.5)

    def test_split_route_invariant(self):
        plan = route()
        plan["sectors"] = [sector(str(i), x) for i, x in enumerate([20, 6, 9, 20, 30, 15])]
        result = racing.audit(plan)
        self.assertAlmostEqual(result["lap_s"], 10)
        self.assertEqual(len(result["braking"]), 1)
        self.assertAlmostEqual(result["braking"][0]["required_sight"], 68)
        self.assertEqual(result["issues"], [])

    def test_braking_or_reaction(self):
        plan = route()
        for sight, expected in [(49.99, ["BRAKING"]), (50, ["REACTION"]),
                                (67.999, ["REACTION"]), (68, [])]:
            plan["finish"]["sight"] = sight
            self.assertEqual(codes(plan), expected)
        plan["finish"]["sight"] = 120
        plan["reaction_s"] = 5
        self.assertEqual(codes(plan), [])
        plan["reaction_s"] = 5.1
        self.assertEqual(codes(plan), ["REACTION"])
        self.assertIsNone(racing.audit(plan)["braking"][0]["required_sight"])

    def test_maximum_start_and_impossible_start(self):
        plan = route()
        plan.update(entry_speed=math.sqrt(800), reaction_s=0)
        plan["finish"]["sight"] = 100
        self.assertAlmostEqual(racing.audit(plan)["lap_s"], math.sqrt(800) / 4)
        self.assertEqual(codes(plan), [])
        plan["entry_speed"] += 0.1
        result = racing.audit(plan)
        self.assertEqual(codes(plan), ["ENTRY_BRAKE"])
        self.assertIsNone(result["lap_s"])
        self.assertIsNone(result["longest_pass_s"])
        self.assertEqual(result["distance"], 100)
        self.assertEqual(result["sectors"], [])

    def test_standing_start_boost_does_not_instantly_raise_speed(self):
        plan = route()
        del plan["finish"]
        plan["sectors"] = [sector("a", 50), sector("b", 50, accel=12)]
        result = racing.audit(plan)
        self.assertEqual(result["sectors"][0]["exit_speed"], 20)
        self.assertEqual(result["sectors"][1]["exit_speed"], 40)
        self.assertAlmostEqual(result["lap_s"], 5 + 20 / 12)
        self.assertEqual(result["braking"], [])

    def test_closed_single_sector_no_double_count(self):
        plan = self.plan
        plan["sectors"] = [sector(length=400, cap=10, overtake=True)]
        result = racing.audit(plan)
        self.assertEqual(result["lap_s"], 40)
        self.assertEqual(result["longest_pass_s"], 40)
        self.assertEqual(result["braking"], [])
        plan["min_lap_s"] = 40
        plan["max_lap_s"] = 40
        self.assertEqual(codes(plan), [])
        plan["max_lap_s"] = plan["min_lap_s"] = 41
        self.assertEqual(codes(plan), ["SHORT"])
        plan["max_lap_s"] = plan["min_lap_s"] = 39
        self.assertEqual(codes(plan), ["LONG"])

    def test_pass_visibility_across_line(self):
        plan = route()
        del plan["finish"], plan["entry_speed"]
        plan.update(loop=True, min_pass_s=10, sectors=[sector("a", 50, 10, overtake=True),
                    sector("b", 50, 10), sector("c", 50, 10, overtake=True)])
        self.assertEqual(codes(plan), [])
        self.assertEqual(racing.audit(plan)["longest_pass_s"], 10)
        plan.update(loop=False, entry_speed=10)
        self.assertEqual(codes(plan), ["PASS"])
        plan["sectors"][0]["width"] = 5.49
        self.assertEqual(codes(plan), ["WIDTH", "PASS"])
        plan["sectors"][1]["width"] = 2.99
        self.assertEqual(codes(plan), ["WIDTH", "WIDTH", "PASS"])

    def test_bad_plans(self):
        for delta in [{"loop": 1}, {"sectors": []}, {"reaction_s": True}, {"accel": 0},
                      {"brake": math.inf}, {"clearance": -1}, {"unexpected": True},
                      {"finish": {"speed_cap": 0}}, {"loop": True}, {"sectors": [sector(), sector()]},
                      {"min_lap_s": 9, "max_lap_s": 8}, {"entry_speed": None}]:
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                racing.audit(dict(route(), **delta))
        for delta in [{"length": 0}, {"radius": -1}, {"grip": 0.5}, {"overtake": 1},
                      {"sight": -0.1}, {"width": False}, {"accel": 0}, {"speed_cap": math.nan}]:
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                racing.audit(dict(route(), sectors=[dict(sector(), **delta)]))

    def test_cli_statuses_and_json(self):
        run = subprocess.run([sys.executable, "-B", "scripts/racing.py", "assets/racing.json", "--json"],
                             cwd=SKILL, capture_output=True)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout), racing.audit(self.plan))
        out = io.StringIO()
        plan = route()
        plan["entry_speed"] = 90
        with patch.object(sys, "argv", ["racing.py", "plan.json", "--json"]), \
                patch.object(sys, "stdout", out), patch.object(sys, "stderr", io.StringIO()):
            with patch.object(Path, "read_text", return_value=json.dumps(plan)):
                self.assertEqual(racing.main(), 1)
                self.assertEqual(json.loads(out.getvalue())["status"], "review")
            with patch.object(Path, "read_text", return_value='{"x":0,"x":1}'):
                self.assertEqual(racing.main(), 2)


if __name__ == "__main__":
    unittest.main()
