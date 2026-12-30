from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import population
import staging


def fixture():
    return json.loads((SKILL / "assets/staging.json").read_text(encoding="utf-8"))


def small():
    p = fixture()
    p["catalog"] = {"banc": {"kind": "prop", "size": [2, 1], "places": ["quai"]}}
    p["quotas"] = {"prop": [1, 2, 3]}
    p["slots"] = {str(i): {"at": [x, 2], "accepts": ["banc"]} for i, x in enumerate([8, 9, 10])}
    for key in ("seed", "variants", "gaps"):
        del p[key]
    return p


class Staging(unittest.TestCase):
    def test_example_and_export(self):
        plan = fixture()
        saved = deepcopy(plan)
        result = staging.audit(plan)
        self.assertEqual(plan, saved)
        self.assertEqual(result["status"], "within_model")
        self.assertEqual(result["deviation"], 0)
        self.assertEqual(result["counts"]["enemy"], 2)
        self.assertEqual(result["appearance"]["poste"]["yaw_deg"], 180)
        self.assertEqual({e["slot"] for e in result["excluded"]},
                         {"face au sas", "entrée du dépôt", "sous la flèche"})
        self.assertFalse(population.audit(result["population"])["issues"])
        self.assertEqual(len({result["appearance"][k]["variant"] for k, item in result["items"].items()
                              if item["family"] == "palette"}), 2)

    def test_overlap_allows_edge_contact(self):
        r = staging.audit(small())
        self.assertEqual(set(r["items"]), {"0", "2"})
        self.assertEqual(r["deviation"], 0)

    def test_backtrack_changes_first_choice(self):
        p = small()
        p["slots"]["0"]["at"][0], p["slots"]["1"]["at"][0] = 9, 8
        self.assertEqual(set(staging.audit(p)["items"]), {"1", "2"})

    def test_minimum_and_target_differ(self):
        p = small()
        p["gaps"] = [dict(a="banc", b="banc", min=.01)]
        r = staging.audit(p)
        self.assertTrue(r["complete"])
        self.assertEqual((r["counts"]["prop"], r["deviation"]), (1, 1))
        self.assertFalse(r["issues"])
        p["quotas"]["prop"][0] = 2
        r = staging.audit(p)
        self.assertIsNone(r["items"])
        self.assertEqual(r["issues"][0]["code"], "NO_LAYOUT")

    def test_zero_allowed(self):
        p = small()
        p["quotas"]["prop"] = [0, 0, 0]
        self.assertEqual(staging.audit(p)["items"], {})

    def test_seed_and_exclusive_groups(self):
        p = small()
        for item in p["slots"].values():
            item["exclusive"] = "couloir"
        r = staging.audit(p)
        self.assertEqual(r, staging.audit(p))
        self.assertEqual(len(r["items"]), 1)
        p["seed"] = 1
        self.assertNotEqual(staging.audit(p)["items"], r["items"])

    def test_fixed_never_dropped(self):
        p = small()
        p["slots"]["0"].update(fixed="banc", at=[5, 8])
        r = staging.audit(p)
        self.assertEqual(r["issues"][0]["code"], "NO_LAYOUT")
        self.assertIn("traverse", r["excluded"][0]["reason"])

    def test_near_and_peak_constraints(self):
        p = fixture()
        p["slots"]["poste"]["at"] = [17, 2]
        self.assertIsNone(staging.audit(p)["items"])
        p = fixture()
        p["zone"]["combat"]["max_active"] = 1
        r = staging.audit(p)
        self.assertEqual(r["counts"]["enemy"], 1)
        self.assertIn("pic d’ennemis", r["conflicts"])

    def test_three_dimensions(self):
        p = small()
        p["dimensions"] = 3
        p["zone"] = dict(place="quai", bounds=[[0, 0, 0], [24, 16, 8]], spawn=[2, 8, 1], body=[1, 1, 2],
                         routes={"sortie": dict(role="exit", boxes=[[[1, 7, 0], [24, 9, 2]]])})
        p["catalog"]["banc"]["size"] = [2, 1, 1]
        p["slots"] = {str(i): dict(at=[4, 8, i+.5], accepts=["banc"]) for i in [1, 2, 3]}
        self.assertEqual(set(staging.audit(p)["items"]), {"2", "3"})

    def test_limits_and_structural_issues(self):
        p = small()
        p["max_states"] = 1
        r = staging.audit(p)
        self.assertEqual(r["issues"][0]["code"], "SEARCH_LIMIT")
        self.assertIsNone(r["items"])
        self.assertFalse(r["complete"])
        p["zone"]["routes"] = {}
        self.assertIn("NO_ACCESS", [i["code"] for i in staging.audit(p)["issues"]])

    def test_partial_witness_not_declared_optimal(self):
        p = small()
        p["slots"]["0"]["at"][0], p["slots"]["1"]["at"][0] = 9, 8
        r = staging.audit(dict(p, max_states=4))
        self.assertFalse(r["complete"])
        self.assertEqual((r["status"], r["deviation"]), ("review", 1))
        self.assertEqual(r["issues"][0]["code"], "SEARCH_LIMIT")
        self.assertFalse(population.audit(r["population"])["issues"])
        self.assertEqual(staging.audit(p)["deviation"], 0)

    def test_bad_values(self):
        for args in ({"max_states": False}, {"seed": .5}, {"slots": {}}, {"quotas": {"prop": [2, 1, 3]}},
                     {"variants": {"banc": ["a", "a"]}}, {"gaps": [dict(a="X", b="banc", min=1)]}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                staging.audit(dict(small(), **args))
        for args in ({"at": [1]}, {"fixed": "autre"}, {"accepts": ["banc", "banc"]}, {"yaw_deg": 360}):
            p = small()
            p["slots"]["0"].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                staging.audit(p)

    def test_against_exhaustive_layouts(self):
        rng = random.Random(13)
        for _ in range(75):
            xs = [rng.randint(2, 21) for _ in range(6)]
            p = small()
            p["slots"] = {str(i): dict(at=[x, 3], accepts=["banc"]) for i, x in enumerate(xs)}
            low, target, high = sorted(rng.randint(0, 6) for _ in range(3))
            p["quotas"]["prop"] = [low, target, high]
            gap = rng.randint(0, 3)
            p["gaps"] = [dict(a="banc", b="banc", min=gap)]
            scores = []
            for flags in product((False, True), repeat=len(xs)):
                chosen = sorted(x for x, active in zip(xs, flags) if active)
                if low <= len(chosen) <= high and all(b-a >= 2+gap for a, b in zip(chosen, chosen[1:])):
                    scores.append(abs(target-len(chosen)))
            r = staging.audit(p)
            self.assertTrue(r["complete"])
            self.assertEqual(r["deviation"], min(scores, default=None))

    def test_cli(self):
        for asset, code in (("staging", 0), ("after", 2)):
            p = subprocess.run([sys.executable, "scripts/staging.py", f"assets/{asset}.json", "--json"],
                               cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertEqual(p.returncode, code, p.stderr)
            if code == 0:
                self.assertEqual(json.loads(p.stdout)["deviation"], 0)
            else:
                self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
