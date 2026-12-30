from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import seeds


def run(seed="07", seconds=90, signature=("gué", "tour"), outcome="completed", **metrics):
    return dict(seed=seed, active_s=seconds, signature=list(signature), outcome=outcome, **metrics)


def campaign(*runs, **targets):
    thresholds = dict(min_seeds=1, min_active_s=60, max_active_s=120, min_unique_pct=0)
    thresholds.update(targets)
    return dict(name="Traversée", build="b2", profile="marche", runs=list(runs), targets=thresholds)


def codes(report):
    return [issue["code"] for issue in report["issues"]]


class Seeds(unittest.TestCase):
    def test_asset_is_reproducible(self):
        p = json.loads((SKILL / "assets/seeds.json").read_text(encoding="utf-8"))
        initial = deepcopy(p)
        report = seeds.audit(p)
        self.assertEqual(p, initial)
        self.assertEqual(report, seeds.audit(p))
        self.assertEqual(report["status"], "within_model")
        self.assertEqual((report["seeds"], report["runs"], report["clean_seeds"]), (4, 8, 4))
        self.assertEqual(report["worst"]["stall_ms"], {"seed": "0256", "value": 96})
        self.assertEqual(report["rerun"], [])

    def test_seed_weight_independent_of_repetitions(self):
        rows = [run("a", 61)] * 7 + [run("b", 100), run("b", 110), run("c", 115, ("lac",))]
        r = seeds.audit(campaign(*rows))
        self.assertEqual(r["median_active_s"], 105)
        self.assertAlmostEqual(r["unique_pct"], 200 / 3)
        self.assertAlmostEqual(r["dominant_pct"], 200 / 3)
        self.assertEqual(r["families"][0]["seeds"], ["a", "b"])

    def test_distinct_seed_count_and_missing_replays(self):
        p = campaign(run("007"), run("007"), run("7"), min_seeds=3, min_repeats=2)
        p["required"] = ["007", "05", "04"]
        r = seeds.audit(p)
        self.assertCountEqual(codes(r), ["TOO_FEW", "MISSING_SEED", "REPEATS"])
        self.assertEqual(r["seeds"], 2)
        self.assertEqual(r["clean_seeds"], 1)
        self.assertEqual(r["rerun"], ["04", "05", "7"])

    def test_family_normalization_preserves_order_and_multiplicity(self):
        p = campaign(run("b", signature=["GUÉ ", " tour"]), run("b"), run("a"),
                     run("c", signature=["tour", "gué"]), run("d", signature=["gué", "tour", "tour"]),
                     min_unique_pct=75, max_dominant_pct=50)
        r = seeds.audit(p)
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["families"][0], dict(signature=["gué", "tour"], seeds=["a", "b"]))
        self.assertEqual((r["unique_pct"], r["dominant_pct"]), (75, 50))
        p["targets"].update(min_unique_pct=75.1, max_dominant_pct=49.9)
        r = seeds.audit(p)
        self.assertCountEqual(codes(r), ["CLONES", "DOMINANT"])
        self.assertEqual(r["rerun"], ["a", "b"])

    def test_duplicates_include_all_multiple_families(self):
        rows = [run(str(i), signature=[zone]) for i, zone in enumerate(["x", "z", "z", "y", "y", "y"])]
        r = seeds.audit(campaign(*rows, min_unique_pct=100))
        self.assertEqual(codes(r), ["CLONES"])
        self.assertEqual(r["rerun"], ["1", "2", "3", "4", "5"])
        self.assertEqual(r["families"], seeds.audit(campaign(*reversed(rows)))["families"])

    def test_partial_failures_do_not_count_toward_variety(self):
        p = campaign(run("a", signature=["tour"]), run("a"), run("b"),
                     run("b", 0, outcome="blocked"), run("c", 65), min_unique_pct=100)
        r = seeds.audit(p)
        self.assertCountEqual(codes(r), ["UNSTABLE", "SEED_BLOCKED"])
        self.assertEqual(r["blocked"], ["b"])
        self.assertEqual(r["rerun"], ["a", "b"])
        self.assertEqual((r["stable_completed"], r["median_active_s"], r["unique_pct"]), (1, 65, 100))

    def test_all_blocked_no_invented_median_or_variety(self):
        r = seeds.audit(campaign(run("b", 0, [], "blocked"), min_unique_pct=100, max_dominant_pct=0))
        self.assertEqual(codes(r), ["SEED_BLOCKED"])
        self.assertEqual(r["families"], [])
        for key in ("median_active_s", "unique_pct", "dominant_pct"):
            self.assertIsNone(r[key])

    def test_median_cannot_hide_fast_or_slow_completion(self):
        self.assertFalse(seeds.audit(campaign(run(seconds=60), run(seconds=120)))["issues"])
        r = seeds.audit(campaign(run(seconds=59), run(seconds=90), run(seconds=121)))
        self.assertCountEqual(codes(r), ["SEED_SHORT", "SEED_LONG"])
        self.assertEqual(r["median_active_s"], 90)
        self.assertEqual(r["rerun"], ["07"])

    def test_large_finite_medians_can_be_exported(self):
        p = campaign(run("a", 1e308), run("a", 1.2e308), run("b", 1.3e308), max_active_s=1.5e308)
        r = seeds.audit(p)
        self.assertAlmostEqual(r["median_active_s"] / 1e308, 1.2)
        json.dumps(r, allow_nan=False)

    def test_performance_boundaries_missing_samples_and_worst_seed(self):
        p = campaign(run("a", peak_mb=700, stall_ms=0, frame_p95_ms=16),
                     max_peak_mb=700, max_stall_ms=0, max_frame_p95_ms=16)
        self.assertFalse(seeds.audit(p)["issues"])
        p["runs"].extend([run("a", peak_mb=699, stall_ms=0),
                          run("b", peak_mb=701, stall_ms=.1, frame_p95_ms=17)])
        r = seeds.audit(p)
        self.assertCountEqual(codes(r), ["NO_SAMPLE", "MEMORY", "STALL", "FRAME"])
        self.assertEqual(r["worst"]["frame_p95_ms"], dict(seed="b", value=17))
        self.assertEqual(r["clean_seeds"], 0)
        self.assertEqual(r["rerun"], ["a", "b"])

    def test_size_boundaries(self):
        p = campaign(run())
        p["runs"] *= 50_000
        self.assertEqual(seeds.audit(p)["runs"], 50_000)
        p["runs"].append(run())
        with self.assertRaises(ValueError):
            seeds.audit(p)

    def test_bad_values_and_schema(self):
        for args in ({"required": ["x", "x"]}, {"required": [1]}, {"required": [" 07 "]}, {"runs": []},
                     {"build": ""}, {"profile": " "}, {"other": 1}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                seeds.audit(dict(campaign(run()), **args))
        for args in ({"min_seeds": True}, {"min_repeats": 0}, {"max_active_s": 59},
                     {"min_active_s": 0}, {"min_unique_pct": 101}, {"max_dominant_pct": -.1},
                     {"max_frame_p95_ms": 0}, {"max_stall_ms": float("inf")}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                seeds.audit(campaign(run(), **args))
        for args in ({"seed": 7}, {"seed": " 07"}, {"signature": []}, {"signature": [" "]},
                     {"signature": "tour"}, {"active_s": False}, {"active_s": float("nan")},
                     {"active_s": -1}, {"outcome": "unknown"}, {"peak_mb": 0}, {"extra": "x"}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                seeds.audit(campaign(dict(run(), **args)))

    def test_cli(self):
        checks = [(campaign(run()), 0), (campaign(run("017", 5)), 1), (campaign(), 2)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "série.json"
            for data, code in checks:
                path.write_text(json.dumps(data), encoding="utf-8-sig")
                option = ["--json"] if code != 1 else []
                p = subprocess.run([sys.executable, "scripts/seeds.py", str(path), *option], cwd=SKILL,
                                   capture_output=True, encoding="utf-8")
                self.assertEqual(p.returncode, code, p.stderr)
                if code == 0:
                    self.assertEqual(json.loads(p.stdout), seeds.audit(data))
                elif code == 1:
                    self.assertIn("[SEED_SHORT]", p.stdout)
                    self.assertIn("017", p.stdout)
                else:
                    self.assertIn("Entrée invalide", p.stderr)
                    self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
