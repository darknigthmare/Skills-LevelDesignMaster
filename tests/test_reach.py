import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import reach


def example():
    return json.loads((SKILL / "assets" / "reach.json").read_text(encoding="utf-8"))


def far(p):
    p["tasks"]["Lever le loquet"]["grips"]["loquet"]["path"][1][2] = .62


def basic():
    hands = {"left": {"shoulder": [-1, 0, 0], "ready": [-1, 0, 0], "reach": 4},
             "right": {"shoulder": [1, 0, 0], "ready": [1, 0, 0], "reach": 4}}
    return dict(name="Cabine", unit="m", blocks={}, profiles={"A": dict(radius=.1, hands=hands)},
                tasks={"test": {"grips": {"objet": {"path": [[1, 0, 0]], "side": "left"}}}})


class Reach(unittest.TestCase):
    def test_reference(self):
        r = reach.audit(example())
        self.assertEqual(r["status"], "within_model")
        profile = r["tasks"]["Régler les vannes"]["profiles"]["Assis"]
        self.assertEqual(profile["hands"], {"vanne bâbord": "left", "vanne tribord": "right"})
        self.assertGreater(profile["reserve"], .09)
        self.assertIn("réserve", reach.render(r))

    def test_offset_must_help_every_profile(self):
        p = example()
        far(p)
        r = reach.audit(p)
        self.assertEqual([i["code"] for i in r["issues"]], ["GESTURE_CHANGE"])
        task = r["tasks"]["Lever le loquet"]
        self.assertTrue(task["profiles"]["Debout"]["possible"])
        self.assertFalse(task["profiles"]["Assis"]["possible"])
        self.assertEqual(task["correction"]["offset"], [0, 0, -.18])
        self.assertTrue(all(v["possible"] for v in task["correction"]["profiles"].values()))

    def test_smallest_offset_that_works(self):
        p = basic()
        p["profiles"]["A"]["hands"]["left"]["reach"] = 1.6
        p["tasks"]["test"]["offsets"] = {"loin": [-1, 0, 0], "près": [-.4, 0, 0]}
        t = reach.audit(p)["tasks"]["test"]
        self.assertEqual(t["correction"]["label"], "près")
        self.assertAlmostEqual(t["correction"]["profiles"]["A"]["reserve"], 0)

    def test_single_hand_alternative(self):
        p = example()
        del p["profiles"]["Assis"]["hands"]["right"]
        r = reach.audit(p)
        self.assertEqual(len(r["issues"]), 1)
        result = r["tasks"]["Régler les vannes"]["correction"]
        self.assertEqual(result["method"], "alternate")
        self.assertEqual(result["profiles"]["Assis"]["hands"]["index"], "left")

    def test_same_hand_for_two_simultaneous_grips(self):
        p = basic()
        p["tasks"]["test"]["grips"]["B"] = dict(path=[[-1, 0, 0]], side="left")
        r = reach.audit(p)
        self.assertEqual(r["issues"][0]["code"], "NO_GESTURE")

    def test_crossing_hands_between_samples(self):
        p = basic()
        p["tasks"]["test"]["grips"]["B"] = dict(path=[[-1, 0, 0]], side="right")
        t = reach.audit(p)["tasks"]["test"]["profiles"]["A"]
        self.assertFalse(t["possible"])
        self.assertIn("contrôleurs", t["reasons"][0])

    def test_collision_on_approach_and_during_pull(self):
        p = basic()
        p["blocks"] = {"poutre": [[-.05, -.3, -.3], [.05, .3, .3]]}
        for path in ([[1, 0, 0]], [[-1, 0, 0], [1, 0, 0]]):
            p["tasks"]["test"]["grips"]["objet"]["path"] = path
            self.assertIn("poutre", reach.render(reach.audit(p)))

    def test_sphere_rounds_corner_and_contact_counts(self):
        p = basic()
        p["blocks"] = {"coin": [[-.2, .08, .08], [.1, 1, 1]]}
        self.assertFalse(reach.audit(p)["issues"])
        p["blocks"]["coin"][0] = [-.2, .06, .08]
        self.assertTrue(reach.audit(p)["issues"])

    def test_segment_distance_invariant_under_split(self):
        rng = random.Random(300)
        bounds = ([-.25, -.3, -.6], [.75, .3, .5])
        for _ in range(120):
            a, b = ([rng.uniform(-1, 1) for _ in range(3)] for side in range(2))
            u = rng.random()
            middle = [(1-u)*x + u*y for x, y in zip(a, b)]
            initial = reach.segment_gap(a, b, bounds)
            self.assertAlmostEqual(initial, reach.segment_gap(b, a, bounds))
            self.assertAlmostEqual(initial, min(reach.segment_gap(a, middle, bounds),
                                                reach.segment_gap(middle, b, bounds)))
        self.assertAlmostEqual(reach.segment_gap([0, 1, 1], [0, 1, 1], bounds), math.hypot(.7, .5))

    def test_gesture_has_multiple_waypoints(self):
        p = basic()
        p["tasks"]["test"]["grips"]["objet"]["path"] = [[-1, 0, 0], [4, 0, 0], [-1, 0, 0]]
        self.assertIn("portée dépassée", reach.render(reach.audit(p)))

    def test_invalid_inputs(self):
        for mutate in (lambda p: p.update(tasks={}),
                       lambda p: p.update(blocks={"X": [[0, 0, 0], [1, 1, 0]]}),
                       lambda p: p["profiles"]["A"].update(hands={"gauche": None}),
                       lambda p: p["profiles"]["A"].update(radius=True),
                       lambda p: p["profiles"]["A"]["hands"]["left"].update(reach=0),
                       lambda p: p["tasks"]["test"].update(offsets={"X": [0, 0, 0]}),
                       lambda p: p["tasks"]["test"]["grips"].update(B={"path": [[0, 0, 0]]*2}),
                       lambda p: p["tasks"]["test"]["grips"]["objet"].update(side="either"),
                       lambda p: p["tasks"]["test"]["grips"]["objet"].update(path=[[1, 2, math.inf]])):
            p = basic()
            mutate(p)
            with self.assertRaises(ValueError):
                reach.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            src = Path(root) / "contrôleur.json"
            def invoke():
                return subprocess.run([sys.executable, str(SKILL / "scripts/reach.py"), str(src), "--json"],
                                      capture_output=True, encoding="utf-8")
            p = example()
            for code in (0, 1):
                src.write_text(json.dumps(p), encoding="utf-8-sig")
                run = invoke()
                self.assertEqual(run.returncode, code, run.stderr)
                self.assertEqual(json.loads(run.stdout), reach.audit(p))
                far(p)
            src.write_text('{"name":0,"name":1}', encoding="utf-8")
            self.assertEqual(invoke().returncode, 2)
