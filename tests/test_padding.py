import json
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import audit


def circuit(laps=1):
    return {
        "name": "Le hangar", "unit": "m", "speed": 1, "rush_speed": 2,
        "start": "quai", "exit": "fin",
        "nodes": {n: {"zone": n} for n in ("quai", "hall", "atelier", "fin")},
        "edges": [
            {"from": "quai", "to": "hall", "distance": 5},
            {"from": "hall", "to": "atelier", "distance": 10, "speed": 2, "play_s": 3,
             "rush_play_s": 1, "action": "se faufiler", "wait_s": 7},
            {"from": "atelier", "to": "hall", "distance": 4, "play_s": 1,
             "rush_play_s": 0, "action": "sauter", "wait_s": 2},
            {"from": "hall", "to": "fin", "distance": 5},
        ],
        "main": ["quai", "hall"] + ["atelier", "hall"] * laps + ["fin"],
        "targets": {"main_min_s": 23, "main_max_s": 100, "rush_min_s": 0, "min_distance": 24}
    }


def codes(result):
    return [issue["code"] for issue in result["issues"]]


def with_lever():
    plan = circuit(2)
    plan["nodes"]["levier"] = {"zone": "atelier"}
    plan["edges"][3]["needs"] = ["levier"]
    plan["edges"].extend([{"from": "hall", "to": "levier", "distance": 1},
                          {"from": "levier", "to": "hall", "distance": 1}])
    plan["main"][4:4] = ["levier", "hall"]
    return plan


class Padding(unittest.TestCase):
    def test_first_visit_and_reverse_direction_kept(self):
        plan = circuit()
        result = audit.audit(plan)
        self.assertEqual(codes(result), [])
        r = result["routes"]["main"]["repetition"]
        self.assertEqual(r["passages"], [])
        self.assertEqual(r["remaining_active_s"], 23)
        self.assertEqual(r["remaining_distance"], 24)

    def test_only_repeated_passages_once_each(self):
        plan = circuit(3)
        plan["targets"].update(main_min_s=30, min_distance=30)
        result = audit.audit(plan)
        self.assertEqual(codes(result), ["REPEAT", "SHORT", "SMALL"])
        self.assertEqual(result["status"], "review")
        main = result["routes"]["main"]
        self.assertEqual((main["distance"], main["active_s"], main["wait_s"]), (52, 49, 27))
        self.assertEqual(result["sensitivity"]["margin_s"], 19)
        r = main["repetition"]
        self.assertEqual((r["travel_s"], r["play_s"], r["active_s"], r["distance"]), (18, 8, 26, 28))
        self.assertEqual((r["remaining_active_s"], r["remaining_distance"]), (23, 24))
        self.assertEqual([(p["segment"], p["first_segment"]) for p in r["passages"]],
                         [(4, 2), (5, 3), (6, 2), (7, 3)])
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_minimum_equality_and_maximum_on_raw_time(self):
        plan = circuit(2)
        self.assertEqual(codes(audit.audit(plan)), ["REPEAT"])
        plan["targets"]["main_max_s"] = 25
        self.assertEqual(codes(audit.audit(plan)), ["REPEAT", "LONG"])

    def test_partial_overlap_not_whole_loop_removed(self):
        plan = circuit(2)
        plan["main"].pop(-2)
        plan["edges"].append({"from": "atelier", "to": "fin", "distance": 5})
        result = audit.audit(plan)
        self.assertEqual(codes(result), ["REPEAT"])
        r = result["routes"]["main"]["repetition"]
        self.assertEqual(r["passages"], [{"segment": 4, "first_segment": 2,
                                          "from": "hall", "to": "atelier"}])
        self.assertEqual((r["active_s"], r["distance"]), (8, 10))

    def test_lever_unlock_changes_state(self):
        plan = with_lever()
        result = audit.audit(plan)
        self.assertEqual(codes(result), [])
        self.assertEqual(result["routes"]["main"]["repetition"]["passages"], [])
        self.assertIn("levier", result["routes"]["rush"]["path"])

    def test_objective_alone_changes_state_even_if_bypassable(self):
        plan = with_lever()
        plan["nodes"]["levier"]["objective"] = True
        del plan["edges"][3]["needs"]
        self.assertEqual(codes(audit.audit(plan)), ["BYPASS"])

    def test_beats_do_not_masquerade_as_new_progress(self):
        plan = circuit(2)
        plan["nodes"]["atelier"]["beat"] = "La cloche retentit"
        self.assertEqual(codes(audit.audit(plan)), ["REPEAT"])

    def test_only_first_activation_changes_state(self):
        plan = with_lever()
        plan["main"][-1:-1] = ["levier", "hall", "atelier", "hall"]
        r = audit.audit(plan)["routes"]["main"]["repetition"]
        self.assertEqual([(p["segment"], p["first_segment"]) for p in r["passages"]],
                         [(9, 5), (10, 6), (11, 7)])
        self.assertEqual(r["distance"], 15)

    def test_start_does_not_reset_state(self):
        plan = circuit(2)
        plan["edges"][3]["needs"] = ["quai"]
        plan["edges"].append({"from": "hall", "to": "quai", "distance": 2})
        plan["main"][4:4] = ["quai", "hall"]
        r = audit.audit(plan)["routes"]["main"]["repetition"]
        self.assertEqual([p["first_segment"] for p in r["passages"]], [1, 2, 3])

    def test_exploratory_detour_excluded(self):
        plan = circuit()
        plan["explore"] = circuit(3)["main"]
        result = audit.audit(plan)
        self.assertEqual(codes(result), [])
        self.assertEqual(result["routes"]["explore"]["active_s"], 49)
        self.assertNotIn("repetition", result["routes"]["explore"])
        self.assertNotIn("repetition", result["routes"]["rush"])

    def test_stationary_actions_and_passive_time(self):
        plan = circuit(2)
        for edge in plan["edges"][1:3]:
            edge["distance"] = 0
        plan["targets"].update(main_min_s=15, min_distance=10)
        result = audit.audit(plan)
        self.assertEqual(codes(result), ["REPEAT", "SHORT"])
        self.assertEqual(result["routes"]["main"]["repetition"]["active_s"], 4)
        for edge in plan["edges"][1:3]:
            edge.update(play_s=0, rush_play_s=0)
        plan["targets"]["max_wait_s"] = 10
        self.assertEqual(codes(audit.audit(plan)), ["SHORT", "WAIT"])

    def test_invalid_main_not_partially_recounted(self):
        plan = circuit(2)
        plan["main"].insert(-1, "atelier")
        result = audit.audit(plan)
        self.assertEqual(codes(result), ["INVALID_ROUTE"])
        self.assertNotIn("main", result["routes"])


if __name__ == "__main__":
    unittest.main()
