import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import sightlines


def flat():
    return {
        "name": "Atelier", "unit": "tuile", "dimensions": 2, "max_readable": 1, "max_usable": 1,
        "posts": {"seuil": {"at": [0, 0], "facing": [4, 0], "range": 10, "fov_deg": 90}},
        "blocks": {},
        "targets": {"levier": {"kind": "objective", "points": [[4, 0]], "use": {"at": [4, 0], "range": 4}}},
    }


def codes(plan):
    return {i["code"] for i in sightlines.audit(plan)["issues"]}


class Sightlines(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((SKILL / "assets/sightlines.json").read_text(encoding="utf-8"))
        self.threat = self.plan["threats"]["tourelle"]
        self.flat = flat()
        self.target = self.flat["targets"]["levier"]
        self.post = self.flat["posts"]["seuil"]

    def inspect(self):
        return sightlines.audit(self.flat)["posts"]["seuil"]["targets"]["levier"]

    def test_published_example(self):
        result = sightlines.audit(self.plan)
        self.assertEqual(result["status"], "within_model")
        self.assertFalse(result["issues"])
        self.assertEqual(result["posts"]["abri"]["usable"], [])
        self.assertEqual(result["posts"]["console"]["usable"], ["pompe"])
        self.assertEqual(result["posts"]["passerelle"]["usable"], ["vanne"])
        first = result["routes"]["principal"]["tourelle"]
        self.assertEqual((first["post"], first["lead_s"]), ("sortie", 6))

    def test_closed_segment_against_box(self):
        entry = sightlines.entry
        box = [[1, 1], [2, 2]]
        self.assertEqual(entry([0, 0], [4, 4], box), 0.25)
        self.assertEqual(entry([4, 4], [0, 0], box), 0.5)
        self.assertEqual(entry([1, 0], [1, 1], box), 1)
        self.assertEqual(entry([0, 2], [2, 0], box), 0.5)
        self.assertEqual(entry([1.5, 1.5], [1.5, 1.5], box), 0)
        self.assertIsNone(entry([0, 0], [0, 4], box))
        self.assertIsNone(entry([0, 0], [0.9, 0.9], box))
        self.assertIsNone(entry([3, 3], [4, 4], box))

    def test_nearest_blocker_not_first_in_file(self):
        self.flat["blocks"] = {"loin": {"box": [[3, -1], [3.2, 1]]},
                               "près": {"box": [[1, -1], [2, 1]]}}
        self.post["must_see"] = ["levier"]
        self.assertEqual(codes(self.flat), {"MISSING_VIEW"})
        self.assertEqual(self.inspect()["samples"][0]["blocker"], "près")

    def test_fov_and_distance_boundaries(self):
        self.target["points"] = [[4, 4], [4, -4.01], [10, 0], [10.01, 0], [-4, 0], [0, 0]]
        self.assertEqual([s["result"] for s in self.inspect()["samples"]],
                         ["clear", "cone", "clear", "range", "cone", "clear"])
        self.post["fov_deg"] = 360
        self.assertEqual(self.inspect()["samples"][4]["result"], "clear")

    def test_glass_blocks_use_but_not_sight(self):
        self.flat["blocks"]["vitre"] = {"box": [[1, -1], [2, 1]], "channels": ["use", "fire"]}
        self.post.update(must_see=["levier"], must_use=["levier"])
        self.assertEqual(codes(self.flat), {"NO_USE"})
        self.assertTrue(self.inspect()["readable"])
        self.assertEqual(self.inspect()["action"]["blocker"], "vitre")

    def test_readable_but_out_of_reach(self):
        self.target["use"]["range"] = 1
        self.assertTrue(self.inspect()["readable"])
        self.assertFalse(self.inspect()["usable"])
        self.post["hand"] = [3, 0]
        self.assertTrue(self.inspect()["usable"])

    def test_interaction_requires_clear_sight_to_handle(self):
        self.target["use"]["at"] = [2, 1]
        self.flat["blocks"]["rideau"] = {"box": [[0.9, 0.4], [1.1, 0.6]], "channels": ["sight"]}
        self.assertTrue(self.inspect()["readable"])
        self.assertFalse(self.inspect()["usable"])
        self.target["use"]["needs_sight"] = False
        self.assertTrue(self.inspect()["usable"])

    def test_partial_visibility_still_reveals(self):
        self.target.update(points=[[4, 0], [4, 2]], min_points=2)
        self.flat["blocks"]["caisse"] = {"box": [[1, -0.3], [2, 0.3]]}
        self.post["must_hide"] = ["levier"]
        self.assertEqual(codes(self.flat), {"EARLY_REVEAL"})
        self.assertFalse(self.inspect()["readable"])
        self.assertFalse(self.inspect()["usable"])

    def test_separate_glimpse_from_reading_range(self):
        self.target["read_range"] = 3.9
        self.post["must_see"] = ["levier"]
        self.assertEqual(codes(self.flat), {"MISSING_VIEW"})
        self.assertTrue(self.inspect()["glimpsed"])

    def test_objective_limits_count_targets_not_samples(self):
        self.target["points"].append([4, 0.2])
        self.assertFalse(codes(self.flat))
        self.flat["targets"]["autre"] = {"kind": "objective", "points": [[2, 1]],
                                        "use": {"at": [2, 1], "range": 3}}
        self.assertEqual(codes(self.flat), {"VISIBLE_CLUSTER", "USE_CLUSTER"})
        self.flat["targets"]["autre"]["use"]["range"] = 1
        self.assertEqual(codes(self.flat), {"VISIBLE_CLUSTER"})

    def test_3d_low_cover_height_and_hit_position(self):
        self.plan["blocks"]["parapet"]["box"][1][2] = 1.3
        result = sightlines.audit(self.plan)
        self.assertFalse(result["issues"])
        post = result["posts"]["sortie"]
        self.assertIn("vanne", post["readable"])
        self.assertEqual(post["threats"]["tourelle"]["blocker"], "parapet")
        self.assertEqual(result["routes"]["principal"]["tourelle"]["post"], "passerelle")

    def test_open_spawn_and_early_reveal(self):
        del self.plan["blocks"]["cloison"]
        self.assertEqual(codes(self.plan), {"EXPOSED", "EARLY_REVEAL", "VISIBLE_CLUSTER", "SHORT_CUE"})

    def test_prior_notice_is_local_to_route(self):
        self.plan["routes"]["reprise"] = [{"post": "sortie", "at_s": 0}]
        result = sightlines.audit(self.plan)
        self.assertEqual([i["code"] for i in result["issues"]], ["NO_CUE"])
        self.assertIsNone(result["routes"]["reprise"]["tourelle"]["lead_s"])
        self.assertEqual(result["routes"]["principal"]["tourelle"]["lead_s"], 6)

    def test_warning_and_threat_cone(self):
        self.threat["warning_s"] = 6.01
        self.assertEqual(codes(self.plan), {"SHORT_CUE"})
        self.threat["facing"] = [1, 0, 0]
        self.assertFalse(codes(self.plan))
        self.assertFalse(sightlines.audit(self.plan)["routes"]["principal"])

    def test_inside_prop_not_safe(self):
        self.plan["blocks"]["erreur"] = {"box": [[17, -1, 0], [19, 1, 2]]}
        self.assertEqual(codes(self.plan), {"INSIDE"})
        self.flat["blocks"]["erreur"] = {"box": [[-1, -1], [1, 1]]}
        self.assertEqual(codes(self.flat), {"INSIDE"})

    def test_validation(self):
        for key, value in [("dimensions", 4), ("max_usable", True), ("max_readable", -1),
                           ("targets", {}), ("posts", []), ("blocks", {"m": {"box": [[1, 1], [0, 2]]}}),
                           ("blocks", {"m": {"box": [[0, 0], [1, 1]], "channels": ["x"]}})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                sightlines.audit({**self.flat, key: value})
        for opt in [{"facing": [0, 0]}, {"fov_deg": 361}, {"range": float("inf")}, {"must_see": ["?"]},
                    {"must_use": ["levier", "levier"]}, {"must_hide": ["levier"], "must_see": ["levier"]},
                    {"at": [0, True]}, {"at": [float("nan"), 0]}, {"hand": [1]}]:
            with self.subTest(opt=opt), self.assertRaises(ValueError):
                sightlines.audit({**self.flat, "posts": {"test": {**self.post, **opt}}})
        for opt in [{"points": []}, {"points": [[1, 2], [1, 2]]}, {"min_points": 2},
                    {"read_range": 0}, {"kind": "?"}, {"use": {"at": [1, 2], "range": -1}}]:
            with self.subTest(opt=opt), self.assertRaises(ValueError):
                sightlines.audit({**self.flat, "targets": {"test": {**self.target, **opt}}})

    def test_invalid_threats_and_routes(self):
        for key, value in [("signal", "pompe"), ("signal", "?"), ("warning_s", -1)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                sightlines.audit({**self.plan, "threats": {"danger": {**self.threat, key: value}}})
        for route in [[], [{"post": "abri", "at_s": 0}], [{"post": "?", "at_s": 0}]]:
            with self.subTest(route=route), self.assertRaises(ValueError):
                sightlines.audit({**self.plan, "routes": {"test": route}})
        self.plan["routes"]["principal"][1]["at_s"] = 0
        with self.assertRaises(ValueError):
            sightlines.audit(self.plan)

    def test_cli(self):
        bad = deepcopy(self.flat)
        bad["max_readable"] = 0
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "postes.json"
            for data, code in [(json.dumps(self.flat), 0), (json.dumps(bad), 1), ('{"x":0,"x":1}', 2)]:
                path.write_text(data, encoding="utf-8-sig")
                run = subprocess.run([sys.executable, str(SKILL / "scripts/sightlines.py"), str(path), "--json"],
                                     capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code == 2:
                    self.assertIn("Plan invalide", run.stderr)
                else:
                    self.assertEqual(json.loads(run.stdout)["status"], "review" if code else "within_model")


if __name__ == "__main__":
    unittest.main()
