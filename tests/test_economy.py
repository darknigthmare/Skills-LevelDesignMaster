import json
import subprocess
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import economy


def load(name):
    return json.loads((SKILL / "assets" / f"{name}.json").read_text(encoding="utf-8"))


def codes(report):
    return [issue["code"] for issue in report["issues"]]


class Economy(unittest.TestCase):
    def test_build(self):
        plan = load("builder")
        report = economy.simulate(plan)
        self.assertEqual(codes(report), [])
        self.assertEqual(report["stock"]["maisons"], 2)
        self.assertIn("debiter", report["steps"][0]["unlocked"])
        self.assertEqual(report["steps"][1]["stock"]["bois"], 5)
        self.assertEqual(plan["initial"]["bois"], 6)
        self.assertEqual(report["available"], [])

    def test_wrong_first_build_blocks_progress(self):
        plan = load("builder")
        plan["sequence"] = ["construire_maison", "construire_scierie"]
        report = economy.simulate(plan)
        self.assertEqual(codes(report), ["BLOCKED", "NO_MOVE"])
        self.assertEqual(report["stock"]["bois"], 2)
        self.assertEqual(report["missing"], {"maisons": 1})

    def test_output_cannot_finance_prerequisite(self):
        plan = load("builder")
        plan["sequence"] = ["debiter"]
        report = economy.simulate(plan)
        self.assertEqual(codes(report), ["BLOCKED"])
        self.assertEqual(report["stock"], plan["initial"])
        self.assertIn("needs", report["issues"][0]["detail"][0])

    def test_duel(self):
        report = economy.simulate(load("cards"))
        self.assertEqual(codes(report), [])
        self.assertEqual(report["steps"][1]["unlocked"], ["riposter"])
        self.assertEqual(report["stock"]["carte_eclair"], 0)

    def test_early_counter_is_not_a_deadlock(self):
        plan = load("cards")
        plan["sequence"].insert(0, "riposter")
        report = economy.simulate(plan)
        self.assertEqual(codes(report), ["BLOCKED"])
        self.assertEqual(report["available"], ["parer"])
        self.assertEqual(report["steps"], [])

    def test_capacity_is_atomic(self):
        plan = load("cards")
        plan["limits"]["mana"] = 2
        report = economy.simulate(plan)
        self.assertEqual(codes(report), ["BLOCKED", "NO_MOVE"])
        self.assertEqual(report["stock"]["garde"], 1)
        self.assertEqual(report["stock"]["mana"], 1)
        self.assertIn("plafond", report["issues"][0]["detail"][0])

    def test_no_self_funding(self):
        plan = load("cards")
        plan["initial"]["mana"] = 0
        plan["actions"]["parer"]["gain"]["mana"] = 2
        self.assertIn("BLOCKED", codes(economy.simulate(plan)))

    def test_incomplete_sequence(self):
        plan = load("cards")
        plan["sequence"].pop()
        self.assertEqual(codes(economy.simulate(plan)), ["GOAL_MISSED"])

    def test_trace_first_mismatch(self):
        plan = load("cards")
        plan.update(source="trace", observed=[{"mana": 1}, {"mana": 3}, {"degats": 5}])
        self.assertFalse(economy.simulate(plan)["issues"])
        plan["observed"][1]["mana"] = 2
        report = economy.simulate(plan)
        self.assertEqual(codes(report), ["TRACE_MISMATCH"])
        self.assertEqual(len(report["steps"]), 2)

    def test_invalid_inputs(self):
        for value in (True, 1.5, -1, "7", None, float("inf")):
            plan = load("cards")
            plan["initial"]["mana"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                economy.simulate(plan)
        for args in ({"source": "trace"}, {"sequence": ["absent"]}, {"limits": {"mana": 1}},
                     {"goal": {"faute": 2}}, {"observed": []}, {"actions": {"x": {"cosst": {"mana": 1}}}}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                economy.simulate(dict(load("cards"), **args))
        with self.assertRaises(ValueError):
            json.loads('{"x": 0, "x": 1}', object_pairs_hook=economy.unique)

    def test_cli(self):
        for name, status in (("builder", 0), ("cards", 0), ("before", 2)):
            cmd = [sys.executable, "scripts/economy.py", f"assets/{name}.json", "--json"]
            result = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, status, result.stderr)
            if status == 0:
                self.assertFalse(json.loads(result.stdout)["issues"])
            else:
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
