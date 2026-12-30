import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import benchmarks
import sessions


def sample():
    return json.loads((SKILL / "assets" / "benchmarks.json").read_text(encoding="utf-8"))


def run(n, t, replay=0, optional=0, pause=0, outcome="completed"):
    return dict(id=str(n), main_s=t, replay_s=replay, optional_s=optional, nonplay_s=pause,
                elapsed_s=t+replay+optional+pause, outcome=outcome, profile="discovery", source="new_player")


def batch(values):
    return [run(i, value) for i, value in enumerate(values)]


def codes(r):
    return {i["code"] for i in r["issues"]}


def center(data):
    seq = sorted(data)
    return (seq[(len(seq)-1)//2]+seq[len(seq)//2])/2


class Benchmarks(unittest.TestCase):
    def test_inclusive_decimal_threshold(self):
        p = sample()
        for ref in p["references"]:
            ref["runs"] = batch([300.04]*3)
        p["candidate"]["runs"] = batch([255.034]*3)
        p["targets"]["min_shortest_pct"] = 85
        report = benchmarks.audit(p)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["band"]["missing_s"], 0)

    def test_sample(self):
        p = sample()
        s = sessions.audit(json.loads((SKILL/"assets"/"sessions.json").read_text(encoding="utf-8")))
        p["candidate"]["runs"] = s["runs"]
        r = benchmarks.audit(p)
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["candidate"]["median_s"], 382)
        self.assertEqual(r["candidate"]["overhead_s"], 37)
        self.assertEqual(r["band"], dict(reference_s=400, low_s=340, high_s=500, floor_s=279.2,
                                         delta_s=-18, ratio_pct=95.5, missing_s=0, spread_s=20))
        self.assertIn("Le canal", benchmarks.render(r))

    def test_equal_level_weights_despite_population(self):
        p = sample()
        p["references"][0]["runs"] = batch([150]*501)
        p["references"][1]["runs"] = batch([300, 450, 450, 600])
        p["references"][2]["runs"] = batch([550, 550, 600])
        r = benchmarks.audit(p)
        self.assertEqual(r["band"]["reference_s"], 450)
        self.assertEqual(r["band"]["spread_s"], 100)
        self.assertEqual(r["band"]["floor_s"], 240)
        self.assertEqual(r["band"]["missing_s"], .5)
        self.assertEqual(codes(r), {"BENCH_SHORT"})

    def test_odd_even_levels_and_no_weighting_by_runs(self):
        rng = random.Random(7002)
        for _ in range(75):
            p = sample()
            levels = [[rng.randrange(20, 2000) for _ in range(rng.randint(3, 18))]
                      for _ in range(rng.randint(2, 8))]
            p["references"] = [dict(p["references"][0], level=str(k), runs=batch(values))
                               for k, values in enumerate(levels)]
            b = benchmarks.audit(p)["band"]
            medians = [center(row) for row in levels]
            self.assertEqual(b["reference_s"], center(medians))
            self.assertEqual(b["spread_s"], center([abs(t-center(medians)) for t in medians]))
            self.assertAlmostEqual(b["floor_s"], center([min(row) for row in levels])*.8)

    def test_abandons_do_not_shorten_winning_runs(self):
        p = sample()
        p["candidate"]["runs"].extend([run(i, 2, outcome="abandoned") for i in range(4)])
        r = benchmarks.audit(p)
        self.assertEqual(codes(r), {"DROPOUT"})
        self.assertEqual(r["candidate"]["completed"], 3)
        self.assertEqual(r["candidate"]["attempts"], 7)
        self.assertEqual(r["candidate"]["median_s"], 382)
        self.assertEqual(r["candidate"]["shortest_s"], 371.8)
        self.assertIsNotNone(r["band"])

    def test_reference_dropout_blocks_comparison(self):
        p = sample()
        p["references"][0]["runs"].extend([run(i, 10, outcome="abandoned") for i in range(2)])
        r = benchmarks.audit(p)
        self.assertEqual(codes(r), {"DROPOUT"})
        self.assertIsNone(r["band"])
        self.assertIn("insuffisant", benchmarks.render(r))

    def test_no_wins_and_insufficient_sample(self):
        p = sample()
        p["candidate"]["runs"] = [run(1, 0, pause=15, outcome="abandoned")]
        r = benchmarks.audit(p)
        self.assertEqual(codes(r), {"DROPOUT", "BENCH_SAMPLE"})
        self.assertIsNone(r["band"])
        self.assertIsNone(r["candidate"]["median_s"])
        self.assertIsNone(r["candidate"]["shortest_s"])
        self.assertIsNone(r["candidate"]["overhead_s"])
        p = sample()
        p["references"][0]["runs"].pop()
        self.assertEqual(codes(benchmarks.audit(p)), {"BENCH_SAMPLE"})
        self.assertIsNone(benchmarks.audit(p)["band"])

    def test_replays_and_optional_time_do_not_inflate_duration(self):
        p = sample()
        p["candidate"]["runs"] = [run(i, 250, replay=270+i, optional=310, pause=200)
                                  for i in range(3)]
        r = benchmarks.audit(p)
        self.assertEqual(r["candidate"]["overhead_s"], 471)
        self.assertEqual(r["candidate"]["median_s"], 250)
        self.assertEqual(r["band"]["missing_s"], 90)
        self.assertEqual(codes(r), {"BENCH_SHORT", "BENCH_FAST"})

    def test_shortest_and_median_independent(self):
        for values, expected in (([100, 400, 410], {"BENCH_FAST"}), ([300, 330, 420], {"BENCH_SHORT"}),
                                 ([300, 340, 500], set()), ([300, 500, 530], set()),
                                 ([300, 501, 530], {"BENCH_LONG"})):
            p = sample()
            p["candidate"]["runs"] = batch(values)
            self.assertEqual(codes(benchmarks.audit(p)), expected)
        p["targets"].pop("min_shortest_pct")
        p["candidate"]["runs"] = batch([100, 400, 410])
        self.assertFalse(benchmarks.audit(p)["issues"])

    def test_comparability_and_reference_distinctness(self):
        changes = [lambda p: p.update(context="difficulté différente"),
                   lambda p: p["candidate"].update(context="manette pro"),
                   lambda p: p["references"][0]["runs"][0].update(source="author"),
                   lambda p: p["candidate"]["runs"][0].update(profile="direct"),
                   lambda p: p["references"][0].update(level="  le PhAre "),
                   lambda p: p["candidate"].update(level="La Passe"),
                   lambda p: p.update(profile="direct"),
                   lambda p: p.update(source="bot"),
                   lambda p: p.update(provenance="new_player"),
                   lambda p: p["candidate"].update(build=""),
                   lambda p: p.update(references=p["references"][:1])]
        for fn in changes:
            p = sample()
            fn(p)
            with self.subTest(fn=fn), self.assertRaises(ValueError):
                benchmarks.audit(p)

    def test_distinct_profiles_may_be_used_when_matched(self):
        p = sample()
        p.update(profile="exploration", source="author", provenance="game")
        for group in p["references"] + [p["candidate"]]:
            for row in group["runs"]:
                row.update(profile="exploration", source="author")
        r = benchmarks.audit(p)
        self.assertEqual((r["profile"], r["source"], r["provenance"]), ("exploration", "author", "game"))

    def test_invalid_times_and_thresholds(self):
        for invalid in (run("x", 0), run("x", 0, pause=10), run("x", -1), run("x", 1.1e7),
                        run("x", float("inf")), run("x", True), dict(run("x", 15), elapsed_s=450),
                        dict(run("x", 15), id="A02")):
            p = sample()
            p["candidate"]["runs"][0] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                benchmarks.audit(p)
        for change in (dict(min_ratio_pct=0), dict(min_ratio_pct=126), dict(max_ratio_pct=1001),
                       dict(min_wins=1.5), dict(min_wins=True), dict(min_completion_pct=101),
                       dict(min_shortest_pct=-1), dict(extra=1)):
            p = sample()
            p["targets"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                benchmarks.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "références.json"
            for minimum, code in ((3, 0), (4, 1), (-1, 2)):
                p = sample()
                p["targets"].update(min_wins=minimum)
                data.write_text(json.dumps(p), encoding="utf-8-sig")
                cmd = [sys.executable, str(SKILL/"scripts"/"benchmarks.py"), str(data), "--json"]
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertEqual(json.loads(r.stdout), benchmarks.audit(p))
                else:
                    self.assertNotIn("Traceback", r.stderr)
