import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import audit
import playtests


def load(name):
    return json.loads((SKILL / "assets" / (name + ".json")).read_text(encoding="utf-8"))


def codes(plan):
    return {i["code"] for i in audit.audit(plan)["issues"]}


class Design(unittest.TestCase):
    def setUp(self):
        self.plan = load("after")

    def test_compressed(self):
        self.assertEqual(codes(load("before")),
                         {"CLUSTER", "BYPASS", "SHORT", "SMALL", "CLOSE", "WAIT", "RUSH"})

    def test_estimates(self):
        result = audit.audit(self.plan)
        self.assertEqual(result["issues"], [])
        main, rush, explore = [result["routes"][k] for k in ("main", "rush", "explore")]
        self.assertEqual([main[k] for k in ("distance", "travel_s", "play_s", "active_s", "elapsed_s")],
                         [1440, 480, 960, 1440, 1448])
        self.assertEqual(rush["active_s"], 595)
        self.assertIn("toit", rush["path"])
        self.assertEqual(explore["active_s"], 1720)
        self.assertEqual(main["segments"][-1]["at_s"], 1440)

    def test_stationary(self):
        result = audit.audit(load("vr"))
        self.assertFalse(result["issues"])
        self.assertEqual(result["routes"]["main"]["distance"], 0)
        self.assertEqual(result["routes"]["rush"]["active_s"], 30)

    def test_metroidvania(self):
        plan = load("metroidvania")
        result = audit.audit(plan)
        self.assertFalse(result["issues"])
        routes = result["routes"]
        self.assertIn("verre", routes["rush"]["path"])
        self.assertIn("bassins", routes["main"]["path"])
        self.assertIn("conque", routes["explore"]["path"])
        self.assertGreaterEqual(result["sensitivity"]["fast_travel_normal_actions_s"], 480)
        self.assertLess(routes["main"]["path"].index("dash"), routes["main"]["path"].index("puits_plein"))

    def test_fast_player_learning_normal_actions(self):
        self.plan["rush_speed"] = 8
        result = audit.audit(self.plan)
        self.assertEqual(result["routes"]["main"]["active_s"], 1440)
        self.assertEqual(result["sensitivity"]["fast_travel_normal_actions_s"], 1140)

    def test_sensitivity(self):
        risk = audit.audit(self.plan)["sensitivity"]
        self.assertEqual(risk, dict(margin_s=240, half_action_time_s=960, fast_travel_normal_actions_s=1200,
                                     largest_action=["canal", "radio"], without_largest_action_s=1275))

    def test_passive_padding(self):
        plan = load("before")
        plan["edges"][0]["wait_s"] = 1500
        self.assertIn("SHORT", codes(plan))
        self.assertIn("WAIT", codes(plan))

    def test_optional_content(self):
        self.plan["main"] = self.plan["explore"]
        self.assertTrue({"OPTIONAL_IN_MAIN", "LONG"} <= codes(self.plan))

    def test_long_empty_walk(self):
        self.plan["edges"][0]["distance"] = 240
        self.assertIn("QUIET", codes(self.plan))

    def test_slow_bypass_is_still_a_bypass(self):
        self.plan["edges"].append(dict(to="bac", distance=5000, **{"from": "quai"}))
        self.assertIn("BYPASS", codes(self.plan))
        self.assertNotIn("RUSH", codes(self.plan))

    def test_one_way_trap(self):
        self.plan["edges"] = [e for e in self.plan["edges"] if e["from"] != "archives"]
        self.assertEqual(codes(self.plan), {"SOFTLOCK", "INVALID_ROUTE"})

    def test_gate_requires_return_to_same_place(self):
        self.plan["edges"][8]["needs"].append("archives")
        self.assertEqual(codes(self.plan), {"INVALID_ROUTE"})
        route = audit.audit(self.plan)["routes"]["rush"]["path"]
        self.assertEqual(route.count("grue"), 2)
        self.assertIn("archives", route)

    def test_key_behind_own_door(self):
        self.plan["edges"][0]["needs"] = ["vigie"]
        self.assertTrue({"UNREACHABLE", "LOCKED_EDGE", "NO_EXIT", "INVALID_ROUTE"} <= codes(self.plan))

    def test_technical_waypoint_does_not_reset_quiet(self):
        plan = self.plan
        plan["nodes"]["split"] = {"zone": "quai"}
        plan["edges"][0]["from"] = "split"
        plan["edges"].append({"from": "quai", "to": "split", "distance": 90})
        for path in ("main", "explore"):
            plan[path].insert(1, "split")
        self.assertIn("QUIET", codes(plan))

    def test_limit_is_explicit(self):
        with patch.object(audit, "LIMIT", 2), self.assertRaises(ValueError):
            audit.audit(self.plan)

    def test_bad_values(self):
        for key, x in [("speed", 0), ("speed", True), ("rush_speed", 1), ("distance", -1),
                       ("play_s", float("nan")), ("rush_play_s", 500), ("action", " "),
                       ("needs", ["absent"]), ("distance", float("inf")), ("typo", 1)]:
            plan = load("after")
            plan["edges"][0][key] = x
            with self.subTest(key=key, value=x), self.assertRaises(ValueError):
                audit.audit(plan)

    def test_duplicate_ids(self):
        with self.assertRaises(ValueError):
            json.loads('{"a": 0, "a": 1}', object_pairs_hook=audit.unique)


class Observations(unittest.TestCase):
    def setUp(self):
        self.plan, self.runs = load("after"), load("runs")

    def test_examples_are_not_blind_tests(self):
        result = playtests.analyze(self.plan, self.runs)
        self.assertEqual(result["new_player_discoveries"], 0)
        self.assertFalse(result["issues"])
        group = next(g for g in result["groups"] if g["profile"] == "discovery")
        self.assertEqual(group["medians"]["main_s"], 1265)
        self.assertEqual(group["abandoned_ids"], ["demo-a3"])

    def test_elapsed_cannot_hide_a_short_run(self):
        self.runs[0].update(main_s=100, optional_s=1150, source="new_player")
        result = playtests.analyze(self.plan, self.runs)
        self.assertEqual(result["new_player_discoveries"], 1)
        self.assertEqual(len(result["issues"]), 1)

    def test_double_counting(self):
        self.runs[0]["elapsed_s"] += 1
        with self.assertRaises(ValueError):
            playtests.analyze(self.plan, self.runs)

    def test_no_success(self):
        self.assertTrue(playtests.analyze(self.plan, [self.runs[2]])["issues"])

    def test_invalid_times(self):
        for x in (False, -1, "1", float("inf"), float("nan")):
            self.runs[0]["main_s"] = x
            with self.subTest(value=x), self.assertRaises(ValueError):
                playtests.analyze(self.plan, self.runs)


class Interface(unittest.TestCase):
    def test_commands(self):
        for name, args, expected in [
            ("audit", ["after"], 0), ("audit", ["before"], 1), ("audit", ["runs"], 2),
            ("playtests", ["after", "runs"], 0), ("playtests", ["after", "vr"], 2),
        ]:
            cmd = [sys.executable, f"scripts/{name}.py", "--json"] + [f"assets/{s}.json" for s in args]
            result = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, expected, result.stderr)
            if expected != 2:
                self.assertIn("issues", json.loads(result.stdout))
            else:
                self.assertNotIn("Traceback", result.stderr)

    def test_skill_resources(self):
        import re
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(body.startswith("---\nname: level-design-master\ndescription: "))
        for doc in (SKILL / "SKILL.md", ROOT / "README.md",
                    ROOT / ".claude" / "skills" / "level-design-master" / "SKILL.md"):
            for path in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if not path.startswith("https://"):
                    self.assertTrue((doc.parent / path).exists(), path)


if __name__ == "__main__":
    unittest.main()
