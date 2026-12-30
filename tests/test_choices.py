import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import choices


def load(name="choices"):
    return json.loads((SKILL / "assets" / f"{name}.json").read_text(encoding="utf-8"))


def codes(report):
    return [issue["code"] for issue in report["issues"]]


def loop():
    return dict(name="Cycle", source="design", initial={"a": 1, "b": 0, "fin": 0},
                actions={"aller": {"cost": {"a": 1}, "gain": {"b": 1}},
                         "retour": {"cost": {"b": 1}, "gain": {"a": 1}}},
                goal={"fin": 1})


class Choices(unittest.TestCase):
    def test_duel(self):
        plan = load()
        result = choices.audit(plan)
        self.assertEqual(plan, load())
        self.assertEqual(result["status"], "within_model")
        self.assertEqual(codes(result), [])
        self.assertTrue(result["guaranteed"])
        self.assertTrue(result["first_moves"]["parer"]["guaranteed"])
        self.assertEqual(result["initial_turn"], "player")
        self.assertEqual(result["first_moves"]["encaisser"],
                         dict(possible=False, guaranteed=False, can_end=True))
        self.assertEqual(result["solution"]["actions"], ["parer", "frappe", "riposter"])
        self.assertEqual(result["defeat"]["actions"], ["encaisser"])
        self.assertIsNone(result["trap"])

    def test_real_alternatives_despite_reference_sequence(self):
        plan = load("builder")
        report = choices.audit(plan)
        self.assertTrue(report["guaranteed"])
        self.assertEqual(codes(report), ["TRAP"])
        self.assertEqual(report["trap"]["kind"], "no_action")
        self.assertEqual(report["trap"]["actions"], ["construire_maison"])
        self.assertEqual(report["trap"]["stock"]["bois"], 2)
        self.assertFalse(report["first_moves"]["construire_maison"]["can_end"])
        self.assertEqual(report["solution"]["stock"]["maisons"], 2)
        plan["actions"]["demonter"] = {"cost": {"maisons": 1}, "gain": {"terrains": 1, "bois": 4}}
        self.assertEqual(codes(choices.audit(plan)), [])

    def test_event_cannot_be_chosen_by_player(self):
        plan = load()
        plan["actions"]["riposter"]["cost"]["mana"] = 3
        report = choices.audit(plan)
        self.assertTrue(report["possible"])
        self.assertFalse(report["guaranteed"])
        self.assertEqual(codes(report), ["NO_GUARANTEE", "TRAP"])
        self.assertEqual(report["trap"]["actions"], ["parer", "feinte"])
        self.assertEqual(report["trap"]["stock"]["mana"], 2)

    def test_only_events_when_any_is_legal(self):
        plan = load()
        plan["events"] = ["encaisser"]
        report = choices.audit(plan)
        self.assertEqual(report["initial_turn"], "event")
        self.assertEqual(list(report["first_moves"]), ["encaisser"])
        self.assertEqual(codes(report), ["UNWINNABLE"])
        self.assertEqual(report["states"], 2)
        self.assertIsNone(report["trap"])

    def test_simultaneous_events_with_same_target(self):
        plan = load()
        plan["actions"]["feinte"] = plan["actions"]["frappe"]
        self.assertTrue(choices.audit(plan)["guaranteed"])

    def test_terminal_preempts_actions(self):
        plan = load()
        plan["initial"]["degats"] = 5
        report = choices.audit(plan)
        self.assertEqual(report["initial_turn"], "terminal")
        self.assertEqual(report["first_moves"], {})
        self.assertEqual(report["solution"]["actions"], [])
        self.assertTrue(report["guaranteed"])
        self.assertEqual(report["states"], 1)
        plan["initial"]["defaite"] = 1
        with self.assertRaises(ValueError):
            choices.audit(plan)

    def test_cycle_without_end(self):
        report = choices.audit(loop())
        self.assertEqual(codes(report), ["UNWINNABLE", "TRAP"])
        self.assertEqual(report["trap_states"], 2)
        self.assertEqual(report["trap"]["kind"], "no_terminal_reachable")

    def test_cycle_has_possible_exit_but_no_fairness(self):
        plan = loop()
        plan["actions"]["sortie"] = {"gain": {"fin": 1}}
        self.assertTrue(choices.audit(plan)["guaranteed"])
        plan["events"] = list(plan["actions"])
        report = choices.audit(plan)
        self.assertEqual(codes(report), ["NO_GUARANTEE"])
        self.assertFalse(report["guaranteed"])
        self.assertTrue(report["possible"])
        self.assertEqual(report["trap_states"], 0)

    def test_partial_exploration_never_proves_failure(self):
        plan = dict(load(), max_states=1)
        result = choices.audit(plan)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(codes(result), ["SEARCH_LIMIT"])
        self.assertFalse(result["complete"])
        self.assertIsNone(result["possible"])
        self.assertIsNone(result["guaranteed"])
        self.assertIsNone(result["trap"])
        self.assertTrue(choices.audit(dict(loop(), max_states=2))["complete"])
        with patch.object(choices, "MAX_EVALUATIONS", 1):
            self.assertEqual(codes(choices.audit(loop())), ["SEARCH_LIMIT"])

    def test_win_before_limit_remains_a_witness(self):
        plan = loop()
        plan["actions"] = {"sortie": {"gain": {"fin": 1}}, "stock": {"gain": {"a": 1}}}
        plan["max_states"] = 3
        report = choices.audit(plan)
        self.assertEqual(codes(report), ["SEARCH_LIMIT"])
        self.assertTrue(report["possible"])
        self.assertEqual(report["solution"]["actions"], ["sortie"])
        self.assertIsNone(report["guaranteed"])

    def test_invalid_inputs(self):
        for args in ({"source": "trace"}, {"observed": []}, {"max_states": True},
                     {"max_states": 0}, {"max_states": 50001}, {"events": [None]},
                     {"events": ["feinte", "feinte"]}, {"events": ["inconnu"]},
                     {"loss": {"defaite": 0}}, {"loss": {}}, {"sequence": []},
                     {"actions": {}}, {"limits": {"mana": 1}}, {"unknown": 1}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                choices.audit(dict(load(), **args))

    def test_cli(self):
        for name, status in (("choices", 0), ("builder", 1), ("before", 2)):
            cmd = [sys.executable, "scripts/choices.py", f"assets/{name}.json", "--json"]
            result = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, status, result.stderr)
            if status < 2:
                self.assertEqual(json.loads(result.stdout), choices.audit(load(name)))
            else:
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
