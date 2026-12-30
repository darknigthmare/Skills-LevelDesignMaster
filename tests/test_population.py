import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import population


class Population(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((SKILL / "assets/population.json").read_text(encoding="utf-8"))
        self.quay = self.plan["zones"]["dechargement"]
        self.items = self.quay["items"]

    def codes(self):
        return {issue["code"] for issue in population.audit(self.plan)["issues"]}

    def test_change_of_guard(self):
        result = population.audit(self.plan)
        self.assertFalse(result["issues"])
        quay = result["zones"]["dechargement"]
        self.assertEqual(quay["counts"]["enemy"], 3)
        self.assertEqual(quay["peak_enemies"], 2)
        self.assertEqual(quay["clear_retreats"], 1)
        self.assertEqual(result["zones"]["cabine"]["counts"]["ally"], 1)

    def test_pressure_and_duplicate(self):
        self.items["releve"]["active"] = [29, 60]
        self.assertEqual(self.codes(), {"WAVE", "DUPLICATE"})

    def test_separate_resource_and_prop(self):
        self.items["kit"]["at"] = [17, 15]
        self.assertEqual(self.codes(), {"ANCHOR"})
        self.items["kit"]["at"] = [5, 14]
        self.assertEqual(self.codes(), {"OVERLAP"})
        self.items["kit"]["at"] = [5, 13.5]
        self.assertFalse(self.codes())
        self.items["soins"]["active"] = [0, 60]
        self.assertEqual(self.codes(), {"ANCHOR"})

    def test_clearances_use_footprints(self):
        self.items["couvert_A"]["at"] = [20.5, 13]
        self.items["couvert_B"]["at"] = [27.5, 5]
        self.assertEqual(self.codes(), {"FORBIDDEN", "OUTSIDE"})

    def test_spawn(self):
        self.items["guetteur"]["at"] = [2, 8]
        self.assertTrue({"SPAWN_BLOCKED", "UNSAFE", "BLOCKED", "NO_ACCESS", "RETREAT"} <= self.codes())

    def test_inadequate_width(self):
        self.quay["routes"]["sous_abri"]["boxes"][-1][1][1] = 2.5
        self.assertEqual(self.codes(), {"DISCONNECTED", "RETREAT"})

    def test_no_duplicate_fallback(self):
        routes = self.quay["routes"]
        routes["double"] = routes["sous_abri"]
        self.quay["combat"]["min_retreats"] = 2
        self.assertEqual(self.codes(), {"RETREAT_END", "RETREAT"})

    def test_wrong_place_and_count(self):
        self.items["passager"] = {"family": "pilote", "at": [11, 12]}
        self.assertEqual(self.codes(), {"BUDGET", "CONTEXT"})
        del self.quay["budgets"]["ally"]
        self.assertEqual(self.codes(), {"NO_BUDGET", "CONTEXT"})

    def test_family_minimum(self):
        self.quay["budgets"]["palette"] = [3, 5]
        self.assertEqual(self.codes(), {"BUDGET"})

    def test_3d_head_clearance(self):
        self.plan["dimensions"] = 3
        self.plan["zones"].pop("cabine")
        for family in self.plan["catalog"].values():
            family["size"].append(1)
        self.quay["spawn"].append(1)
        self.quay["body"].append(2)
        for item in self.items.values():
            item["at"].append(0.5)
        for low, high in [self.quay["bounds"], *self.quay["forbidden"].values()]:
            low.append(0)
            high.append(6)
        for route in self.quay["routes"].values():
            for low, high in route["boxes"]:
                low.append(0)
                high.append(2)
        self.items["couvert_B"]["at"] = [16, 8, 2.5]
        self.assertFalse(self.codes())
        self.items["couvert_B"]["at"] = [16, 8, 2.4]
        self.assertEqual(self.codes(), {"BLOCKED", "NO_ACCESS"})

    def test_bad_values(self):
        for bad in ([1], [1, 2, 3], [1, False], [1, float("nan")]):
            self.items["kit"]["at"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                population.audit(self.plan)

    def test_cli_status(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            for pos, status in [([5, 13], 0), ([2, 8], 1), ([0], 2)]:
                self.items["kit"]["at"] = pos
                path.write_text(json.dumps(self.plan), encoding="utf-8")
                cmd = [sys.executable, str(SKILL / "scripts/population.py"), str(path), "--json"]
                result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, status, result.stderr)
                if status < 2:
                    self.assertEqual(bool(json.loads(result.stdout)["issues"]), bool(status))
                else:
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
