import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import shifts


def sample():
    return json.loads((SKILL / "assets" / "shifts.json").read_text(encoding="utf-8"))


def codes(plan):
    return {i["code"] for i in shifts.audit(plan)["issues"]}


class Shifts(unittest.TestCase):
    def test_return_and_persistent_power(self):
        r = shifts.audit(sample())
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["solution"][-1]["at_ms"], 18700)
        self.assertIn("bobine", r["solution"][-1]["flags"])
        self.assertEqual(r["failed_returns"], 0)
        self.assertTrue(r["possible"])
        self.assertEqual(r["states"], 15)

    def test_shortcut_does_not_replace_valid_time(self):
        p = sample()
        p["worlds"]["basse"]["links"][1].pop("needs")
        r = shifts.audit(p)
        self.assertEqual(codes(p), {"SHIFT_BYPASS"})
        self.assertEqual(r["solution"][-1]["at_ms"], 18700)
        self.assertEqual(r["bypass"][-1]["at_ms"], 7000)
        p["min_ms"] = 18701
        self.assertIn("SHIFT_SHORT", codes(p))

    def test_only_bypasses(self):
        p = sample()
        p["worlds"]["basse"]["links"][1].update(without=["bobine"], needs=[])
        r = shifts.audit(p)
        self.assertFalse(r["possible"])
        self.assertTrue({"SHIFT_EXIT", "SHIFT_BYPASS"} <= codes(p))
        self.assertIsNone(r["solution"])

    def test_unsafe_landings_excluded(self):
        for change in ({"floor": False}, {"headroom": 1.84}, {"at": [6, 0, 2]},
                       {"without": ["vanne"]}):
            p = sample()
            p["worlds"]["haute"]["sites"]["ponton"].update(change)
            if "without" in change:
                p["initial"] = ["vanne"]
            result = shifts.audit(p)
            self.assertEqual(result["unsafe_shifts"][0]["shift"], "monter")
            self.assertTrue({"SHIFT_LANDING", "SHIFT_EXIT", "SHIFT_UNUSED"} <= codes(p))
        p = sample()
        p["worlds"]["haute"]["sites"]["ponton"].update(at=[6, 0.25, 1], headroom=1.85)
        self.assertEqual(codes(p), set())

    def test_landing_checked_before_grant(self):
        p = sample()
        p["worlds"]["haute"]["sites"]["ponton"].update(needs=["bobine"], grant=["bobine"])
        self.assertIn("SHIFT_LANDING", codes(p))
        p["initial"] = ["bobine"]
        self.assertNotIn("SHIFT_LANDING", codes(p))

    def test_conditional_trap_and_return(self):
        p = sample()
        p["worlds"]["haute"]["sites"]["abîme"] = dict(at=[0, 0, 0], floor=True, headroom=3)
        p["shifts"]["chute"] = {"from": ["basse", "digue"], "to": ["haute", "abîme"],
                                 "ms": 100, "return": True, "max_drift": 0}
        r = shifts.audit(p)
        self.assertEqual(codes(p), {"SHIFT_RETURN", "SHIFT_TRAP"})
        self.assertEqual(r["trapped"][-1]["site"], "abîme")
        self.assertEqual(r["failed_returns"], 4)
        self.assertEqual(r["return_example"]["shift"], "chute")
        self.assertTrue(r["possible"])

    def test_return_to_same_anchor_required_even_if_win(self):
        p = dict(sample(), min_ms=14000)
        p["shifts"]["descendre"].update(to=["basse", "phare"], max_drift=10, needs=["bobine"])
        self.assertTrue(shifts.audit(p)["possible"])
        self.assertEqual(codes(p), {"SHIFT_RETURN"})
        p["shifts"]["monter"]["return"] = False
        self.assertEqual(codes(p), set())

    def test_two_dimensions(self):
        p = sample()
        p["dimensions"] = 2
        for world in p["worlds"].values():
            for site in world["sites"].values():
                site["at"].pop()
        self.assertFalse(codes(p))

    def test_limit_has_no_false_conclusions(self):
        p = sample()
        p["max_states"] = 2
        r = shifts.audit(p)
        self.assertIsNone(r["possible"])
        self.assertIsNone(r["failed_returns"])
        self.assertFalse(r["complete"])
        self.assertEqual(codes(p), {"SEARCH_LIMIT"})

    def test_bad_inputs(self):
        for update in ({"dimensions": True}, {"name": []}, {"required": ["inconnu"]},
                       {"start": ["basse", []]}, {"unit": " "}, {"max_states": 20001}, {"x":3}):
            with self.assertRaises(ValueError):
                shifts.audit(dict(sample(), **update))
        for update in ({"return": 1}, {"ms": 0}, {"max_drift": float("inf")}, {"to": ["basse", "digue"]},
                       {"needs": ["bobine"], "without": ["bobine"]}):
            p = sample()
            p["shifts"]["monter"].update(update)
            with self.assertRaises(ValueError):
                shifts.audit(p)
        p = sample()
        p["worlds"]["basse"]["sites"]["digue"].update(toggle={"bobine": 90})
        with self.assertRaises(ValueError):
            shifts.audit(p)

    def test_random_worlds_against_all_pairs(self):
        rand = random.Random(124)
        vertices = [(name, str(i)) for name in ("jour", "nuit") for i in range(3)]
        n, inf = len(vertices), 10**8
        for _ in range(100):
            worlds = {key: {"sites": {str(i): dict(at=[0, 0], floor=True, headroom=2)
                                     for i in range(3)}, "links": []} for key in ("jour", "nuit")}
            cross = {}
            distance = [[0 if a == b else inf for b in range(n)] for a in range(n)]
            expected_returns = []
            for a, here in enumerate(vertices[:-1]):
                for b, there in enumerate(vertices):
                    if a == b or (rand.random() < 0.65 and (a, b) != (0, 3)):
                        continue
                    delay = distance[a][b] = rand.randrange(1, 25)
                    if here[0] == there[0]:
                        worlds[here[0]]["links"].append({"from": here[1], "to": there[1], "ms": delay})
                    else:
                        cross[str((a, b))] = {"from": list(here), "to": list(there), "return": True,
                                              "ms": delay, "max_drift": 0}
                        expected_returns.append((a, b))
            for k in range(n):
                for i in range(n):
                    for j in range(n):
                        distance[i][j] = min(distance[i][j], distance[i][k]+distance[k][j])
            p = dict(name="Test", unit="m", dimensions=2, body_height=1, start=list(vertices[0]),
                     exit=list(vertices[-1]), worlds=worlds, shifts=cross, required=[])
            r = shifts.audit(p)
            self.assertEqual(r["possible"], distance[0][-1] < inf)
            self.assertEqual(r["failed_returns"], sum(distance[0][a] < inf and distance[b][a] == inf
                                                    for a, b in expected_returns))
            if r["possible"]:
                self.assertEqual(r["solution"][-1]["at_ms"], distance[0][-1])
                self.assertEqual(r["trapped"] is not None, any(distance[0][a] < inf and
                                 distance[a][-1] == inf for a in range(n)))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "marée.json"
            for value, code in ((sample(), 0), (dict(sample(), min_ms=19000), 1), ({}, 2)):
                path.write_text(json.dumps(value), encoding="utf-8")
                cmd = [sys.executable, str(SKILL / "scripts" / "shifts.py"), str(path), "--json"]
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertTrue(json.loads(r.stdout)["complete"])
