import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import encounters


class EncounterTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((SKILL / "assets" / "encounters.json").read_text(encoding="utf-8"))
        self.attacks = self.plan["attacks"]
        self.waves = self.plan["waves"]
        self.answers = self.plan["answers"]

    def codes(self):
        result = encounters.audit(self.plan)
        self.assertEqual(result["status"], "review" if result["issues"] else "within_model")
        self.assertTrue(all(i["detail"] for i in result["issues"]))
        return [i["code"] for i in result["issues"]]

    def test_example_reserves_energy(self):
        result = encounters.audit(self.plan)
        self.assertEqual(self.codes(), [])
        self.assertEqual(result["peak_pressure"], 4)
        self.assertEqual([step["answer"] for step in result["schedule"]], ["abri", "parade", "abri"])
        self.assertEqual([step["energy_left"] for step in result["schedule"]], [2, 0, 0])

    def test_overlap_with_survivor(self):
        self.waves["grue"]["until_ms"] = 4400
        self.assertCountEqual(self.codes(), ["PRESSURE", "REST"])
        result = encounters.audit(self.plan)
        self.assertEqual(result["peak_pressure"], 5)
        self.assertIn(dict(start_ms=4000, end_ms=4400, active={"grue": 1, "silos": 2}, pressure=5),
                      result["windows"])
        self.assertIsNotNone(result["schedule"])

    def test_touching_waves_and_handoff(self):
        self.waves["grue"]["until_ms"] = 4000
        self.assertEqual(self.codes(), ["REST"])
        del self.plan["min_rest_ms"]
        self.assertEqual(self.codes(), [])
        self.waves["silos"]["start_ms"] = 0
        self.assertEqual(encounters.audit(self.plan)["peak_pressure"], 7)

    def test_survivor_can_attack(self):
        self.attacks["tir"].update(cue_ms=3000, impact_ms=3499)
        self.assertEqual(self.codes(), [])
        self.attacks["tir"]["impact_ms"] = 3500
        with self.assertRaises(ValueError):
            encounters.audit(self.plan)

    def test_empty_script_is_explicit(self):
        self.attacks.clear()
        self.answers.clear()
        self.assertEqual(encounters.audit(self.plan)["schedule"], [])

    def test_local_failures(self):
        self.attacks["tir"]["cue_ms"] = 1401
        self.attacks["pique"]["cue_ms"] = None
        self.attacks["rafale"]["answers"] = []
        self.assertCountEqual(self.codes(), ["SHORT_CUE", "NO_CUE", "NO_ANSWER"])
        self.assertIsNone(encounters.audit(self.plan)["schedule"])

    def test_blocked_during_move_or_on_impact(self):
        for left, right, expected in [(5000, 5400, []), (5401, 5402, ["BLOCKED"]),
                                      (6000, 6100, ["BLOCKED"]), (6001, 6100, [])]:
            with self.subTest(left=left):
                self.answers["abri"]["blocked"] = [[left, right]]
                self.assertEqual(self.codes(), expected)

    def test_alternate_action_when_path_closed(self):
        self.plan["energy"] = 4
        self.answers["abri"]["blocked"] = [[800, 900]]
        result = encounters.audit(self.plan)
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["schedule"][0]["answer"], "parade")

    def test_simultaneous_needs_single_shared_answer(self):
        self.attacks["tir"].update(cue_ms=650, impact_ms=1000)
        self.assertEqual(self.codes(), [])
        schedule = encounters.audit(self.plan)["schedule"]
        self.assertEqual(len(schedule), 2)
        self.assertEqual(schedule[0]["energy_left"], 0)
        self.attacks["pique"]["answers"] = ["abri"]
        self.assertEqual(self.codes(), ["CONFLICT"])

    def test_cheap_slow_answer_can_lose(self):
        self.plan["energy"] = 4
        self.answers["abri"]["recovery_ms"] = 651
        self.answers["parade"]["recovery_ms"] = 650
        self.assertEqual(encounters.audit(self.plan)["schedule"][0]["answer"], "parade")
        self.answers["parade"]["recovery_ms"] += 1
        self.assertEqual(self.codes(), ["RECOVERY"])

    def test_delayed_resource_failure(self):
        self.attacks["pique"]["answers"] = ["parade"]
        self.assertEqual(self.codes(), ["ENERGY"])

    def test_reject_bad_inputs(self):
        for obj, change in [(self.plan, {"energy": True}), (self.plan, {"max_pressure": -1}),
                            (self.waves["grue"], {"survivors": 4}),
                            (self.waves["grue"], {"until_ms": 3000}),
                            (self.waves["silos"], {"until_ms": 9000}),
                            (self.waves["silos"], {"weight": 1.5}),
                            (self.answers["abri"], {"blocked": [[300, 300]]}),
                            (self.answers["abri"], {"unknown": 2}),
                            (self.attacks["tir"], {"wave": "x"}),
                            (self.attacks["tir"], {"answers": ["parade", "parade"]}),
                            (self.attacks["tir"], {"answers": ["y"]})]:
            with self.subTest(change=change):
                before = obj.copy()
                obj.update(change)
                with self.assertRaises(ValueError):
                    encounters.audit(self.plan)
                obj.clear()
                obj.update(before)

    def test_cli_json_and_bad_path(self):
        command = [sys.executable, "-B", "scripts/encounters.py", "--json"]
        ok = subprocess.run(command + ["assets/encounters.json"], cwd=SKILL, capture_output=True)
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(json.loads(ok.stdout), encounters.audit(self.plan))
        bad = subprocess.run(command + ["missing.json"], cwd=SKILL, capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertTrue(bad.stderr)

    def test_cli_review_and_duplicate_keys(self):
        self.plan["energy"] = 0
        out = io.StringIO()
        with patch.object(sys, "argv", ["encounters.py", "plan.json", "--json"]), \
                patch.object(sys, "stdout", out), patch.object(sys, "stderr", io.StringIO()):
            with patch.object(Path, "read_text", return_value=json.dumps(self.plan)):
                self.assertEqual(encounters.main(), 1)
                self.assertEqual(json.loads(out.getvalue())["issues"][0]["code"], "ENERGY")
            with patch.object(Path, "read_text", return_value='{"x":0,"x":1}'):
                self.assertEqual(encounters.main(), 2)
                self.assertIn("répétée", sys.stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
