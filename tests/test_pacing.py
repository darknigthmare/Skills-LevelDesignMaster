import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import pacing


def plan_for(*phases):
    return dict(name="Le quai", decisions=[],
                phases=[dict(id=str(n), active_s=length, intensity=level)
                        for n, (length, level) in enumerate(phases)],
                targets=dict(max_gap_s=60, window_s=10, max_in_window=2,
                             max_peak_s=20, min_rest_s=6, max_repeat=2))


def choices(*times):
    return [dict(at_s=t, verb=f"Choix {i}") for i, t in enumerate(times)]


def codes(report):
    return {i["code"] for i in report["issues"]}


def brute_repeat(verbs):
    best = 0
    for start in range(len(verbs)):
        for length in range(1, 5):
            block = verbs[start:start+length]
            if len(block) < length:
                continue
            n = 1
            while verbs[start+n*length:start+(n+1)*length] == block:
                n += 1
            if n > 1:
                best = max(best, n)
    return best


class Pacing(unittest.TestCase):
    def test_example(self):
        plan = json.loads((SKILL / "assets" / "pacing.json").read_text(encoding="utf-8"))
        report = pacing.audit(plan)
        self.assertEqual(report["status"], "within_model")
        self.assertEqual(report["match_route"], "main")
        self.assertEqual(report["passive_s"], 8)
        self.assertEqual(report["active_s"], 1440)
        self.assertEqual(len(report["peaks"]), 3)

    def test_passive_time_neither_splits_peaks_nor_counts_as_rest(self):
        plan = plan_for((10, 4), (11, 5), (1, 1), (10, 4))
        for phase in plan["phases"]:
            phase["passive_s"] = 100
        report = pacing.audit(plan)
        self.assertEqual(codes(report), {"PLATEAU", "NO_REST"})
        self.assertEqual(report["active_s"], 32)
        self.assertEqual(report["passive_s"], 400)
        self.assertEqual(report["phases"][2], dict(id="2", start_s=21, end_s=22, intensity=1))
        self.assertEqual(report["peaks"], [
            dict(start_s=0, end_s=21, duration_s=21, rest_before_s=None),
            dict(start_s=22, end_s=32, duration_s=10, rest_before_s=1),
        ])

    def test_longest_uninterrupted_rest_resets_after_each_peak(self):
        plan = plan_for((20, 4), (3, 0), (3, 1), (2, 3), (2, 5),
                        (2, 1), (1, 2), (5, 0), (8, 4))
        report = pacing.audit(plan)
        self.assertEqual([p["rest_before_s"] for p in report["peaks"]], [None, 6, 5])
        self.assertEqual([issue["code"] for issue in report["issues"]], ["NO_REST"])
        plan["targets"]["min_rest_s"] = 5
        self.assertFalse(pacing.audit(plan)["issues"])

    def test_no_rest_requirement_and_no_decisions(self):
        plan = plan_for((20, 4), (20, 3), (20, 5))
        plan["targets"]["min_rest_s"] = 0
        report = pacing.audit(plan)
        self.assertFalse(report["issues"])
        self.assertEqual(report["longest_gap"], dict(start_s=0, end_s=60, duration_s=60))
        self.assertEqual(report["busiest"], dict(first_s=None, last_s=None, count=0))
        self.assertIsNone(report["repeat"])
        plan["targets"]["max_gap_s"] = 59
        self.assertEqual(codes(pacing.audit(plan)), {"LULL"})

    def test_gaps_include_start_middle_and_end(self):
        for times, start, end in [((61, 90), 0, 61), ((0, 24, 91), 24, 91), ((0, 30), 30, 100)]:
            plan = dict(plan_for((100, 2)), decisions=choices(*times))
            report = pacing.audit(plan)
            self.assertEqual(report["longest_gap"], dict(start_s=start, end_s=end, duration_s=end-start))
            self.assertEqual(codes(report), {"LULL"})

    def test_half_open_sliding_window_includes_coincident_decisions(self):
        plan = dict(plan_for((30, 1)), decisions=choices(0, 7, 10, 17, 17))
        report = pacing.audit(plan)
        self.assertEqual(codes(report), {"BURST"})
        self.assertEqual(report["busiest"], dict(count=3, first_s=10, last_s=17))
        plan["decisions"] = choices(0, 7, 10, 17, 20, 20)
        plan["targets"]["max_in_window"] = 3
        self.assertFalse(pacing.audit(plan)["issues"])
        plan["targets"]["window_s"] = 1
        self.assertEqual(pacing.audit(plan)["busiest"], dict(count=2, first_s=20, last_s=20))

    def test_repeated_motifs_and_partial_final_copy(self):
        for size in range(1, 6):
            with self.subTest(size=size):
                plan = plan_for((60, 2))
                plan["targets"]["window_s"] = 1
                block = ["Éviter", "viser", "tirer", "charger", "courir"][:size]
                verbs = ["sortir"] + block + [v.upper()+" " for v in block] + block + block[:-1]
                plan["decisions"] = [dict(verb=v, at_s=i) for i, v in enumerate(verbs)]
                report = pacing.audit(plan)
                if size == 5:
                    self.assertIsNone(report["repeat"])
                    self.assertFalse(report["issues"])
                else:
                    self.assertEqual(codes(report), {"ROUTINE"})
                    self.assertEqual(report["repeat"], dict(pattern=[v.casefold() for v in block],
                                                            copies=3, start_s=1, end_s=3*size))
                    plan["targets"]["max_repeat"] = 3
                    self.assertFalse(pacing.audit(plan)["issues"])

    def test_matches_exhaustive_windows_and_motifs_on_250_routes(self):
        rng = random.Random(159)
        for i in range(250):
            plan = plan_for((50, 1))
            window = rng.randint(1, 60)
            plan["targets"]["window_s"] = window
            times = sorted(rng.randrange(50) for _ in range(rng.randrange(35)))
            verbs = [rng.choice("abc") for _ in times]
            plan["decisions"] = [dict(at_s=t, verb=v) for t, v in zip(times, verbs)]
            report = pacing.audit(plan)
            with self.subTest(case=i):
                crowded = max(sum(start <= t < start+window for t in times) for start in range(50))
                self.assertEqual(report["busiest"]["count"], crowded)
                self.assertEqual((report["repeat"] or {}).get("copies", 0), brute_repeat(verbs))
                longest = max(b-a for a, b in zip([0]+times, times+[50]))
                self.assertEqual(report["longest_gap"]["duration_s"], longest)

    def test_invalid_inputs(self):
        p = plan_for((10, 1))
        phase = p["phases"][0]
        for change in (dict(name=" "), dict(match_route="other"), dict(phases=[]), dict(phases=[phase]*2),
                       dict(decisions=None), dict(decisions=choices(10)), dict(decisions=choices(5, 4)),
                       dict(decisions=choices(-1)), dict(decisions=choices(True)),
                       dict(decisions=[dict(verb=" ", at_s=0)]), dict(extra=1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                pacing.audit(dict(p, **change))
        for edit in (dict(active_s=0), dict(active_s=1.5), dict(passive_s=-1),
                     dict(intensity=6), dict(intensity=-1), dict(intensity=True)):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                pacing.audit(dict(p, phases=[dict(phase, **edit)]))
        for key in p["targets"]:
            for bad in (-1 if key == "min_rest_s" else 0, 1_000_000_001, True, 2.5):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    pacing.audit(dict(p, targets=dict(p["targets"], **{key: bad})))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "rythme.json"
            cmd = [sys.executable, "scripts/pacing.py", str(target)]
            valid = json.dumps(plan_for((20, 4)))
            duplicate = '{"name":"autre",' + valid[1:]
            for data, code in ((valid, 0), (json.dumps(plan_for((21, 4))), 1), (duplicate, 2)):
                target.write_text(data, encoding="utf-8-sig")
                r = subprocess.run(cmd+["--json"], cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertIn("busiest", json.loads(r.stdout))
                else:
                    self.assertIn("Entrée invalide", r.stderr)
            target.write_text(json.dumps(plan_for((65, 1))), encoding="utf-8")
            r = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertEqual(r.returncode, 1)
            self.assertIn("[LULL]", r.stdout)


if __name__ == "__main__":
    unittest.main()
