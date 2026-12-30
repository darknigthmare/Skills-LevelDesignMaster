from itertools import combinations
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import checkpoints


def point(pos, existing=False, safe=True, load=0):
    return dict(id=f"p{pos}", at_s=pos, existing=existing, safe=safe, load_s=load)


def basic():
    return dict(name="Réacteur", duration_s=10, max_retry_s=7,
                saves=[point(0, True), point(4), point(7)],
                failures=[dict(id="disjoncteur", at_s=6), dict(id="sortie", at_s=10)])


def codes(plan):
    return {i["code"] for i in checkpoints.audit(plan)["issues"]}


def measure(plan, added):
    active = [s for s in plan["saves"] if s["existing"] or s["id"] in added]
    total = 0
    for f in plan["failures"]:
        earlier = [s for s in active if s["at_s"] < f["at_s"]]
        last = max(earlier, key=lambda s: s["at_s"])
        cost = f["at_s"] - last["at_s"] + last["load_s"]
        if cost > plan["max_retry_s"]:
            return None
        total += cost * f.get("count", 1)
    return total


def brute(plan):
    candidates = [s["id"] for s in plan["saves"] if s["safe"] and not s["existing"]]
    for n in range(len(candidates)+1):
        outcomes = []
        for added in combinations(candidates, n):
            value = measure(plan, added)
            if value is not None:
                outcomes.append((n, value))
        if outcomes:
            return min(outcomes)
    return None


class Checkpoints(unittest.TestCase):
    def test_example(self):
        plan = json.loads((SKILL / "assets" / "checkpoints.json").read_text(encoding="utf-8"))
        result = checkpoints.audit(plan)
        self.assertEqual(result["status"], "within_model")
        self.assertEqual(result["proposal"]["minimum_new"], 0)

    def test_minimize_save_count_then_weighted_retry(self):
        plan = basic()
        actual = checkpoints.audit(plan)
        self.assertEqual(actual["weighted_retry_s"], 16)
        self.assertEqual(actual["proposal"], dict(add=["p4"], minimum_new=1, weighted_retry_s=8))
        self.assertEqual(codes(plan), {"RETRY"})
        plan["failures"][-1]["count"] = 5
        result = checkpoints.audit(plan)
        self.assertEqual(result["weighted_retry_s"], 56)
        self.assertEqual(result["proposal"], dict(add=["p7"], minimum_new=1, weighted_retry_s=21))

    def test_failures_win_ties_with_saves(self):
        plan = basic()
        plan["saves"][-1]["existing"] = True
        plan["failures"] = [dict(id="1", at_s=7), dict(id="2", at_s=7), dict(id="3", at_s=8)]
        r = checkpoints.audit(plan)
        self.assertFalse(r["issues"])
        self.assertEqual([x["save"] for x in r["attempts"]], ["p0", "p0", "p7"])
        self.assertEqual(r["weighted_retry_s"], 15)

    def test_loading_time_can_make_later_save_worse(self):
        plan = basic()
        plan["saves"][-1]["load_s"] = 9
        self.assertEqual(checkpoints.audit(plan)["proposal"]["add"], ["p4"])
        plan["saves"][-1]["existing"] = True
        r = checkpoints.audit(plan)
        self.assertIsNone(r["proposal"])
        self.assertEqual(r["worst"], dict(failure="sortie", save="p7", replay_s=3, retry_s=12))
        self.assertEqual(codes(plan), {"SAVE_GAP", "RETRY"})

    def test_no_proposal_when_existing_spawn_unsafe(self):
        plan = basic()
        plan["saves"][0]["safe"] = False
        self.assertIsNone(checkpoints.audit(plan)["proposal"])
        self.assertEqual(codes(plan), {"UNSAFE_SAVE", "RETRY"})

    def test_never_select_unsafe_candidate(self):
        plan = basic()
        plan["saves"][1]["safe"] = False
        self.assertEqual(checkpoints.audit(plan)["proposal"]["add"], ["p7"])
        plan["saves"][2]["safe"] = False
        self.assertIn("SAVE_GAP", codes(plan))

    def test_addition_budget(self):
        plan = dict(basic(), max_new=1)
        plan["max_retry_s"] = 4
        plan["failures"][0]["at_s"] = 5
        self.assertEqual(checkpoints.audit(plan)["proposal"]["add"], ["p4", "p7"])
        self.assertIn("SAVE_BUDGET", codes(plan))
        plan["max_new"] = 2
        self.assertNotIn("SAVE_BUDGET", codes(plan))

    def test_unmeasured_and_changed_state(self):
        plan = basic()
        plan["saves"][1].update(existing=True, expected={"porte": True, "cle": 1, "zone": "entrée"},
                               restored={"porte": 1, "bonus": 4, "zone": "entrée"})
        r = checkpoints.audit(plan)
        self.assertEqual(r["untested"], ["p0"])
        self.assertEqual(r["issues"], [dict(code="SAVE_STATE", detail="p4 • bonus, cle, porte")])
        plan["saves"][1]["restored"] = plan["saves"][1]["expected"].copy()
        self.assertFalse(codes(plan))

    def test_proposal_matches_exhaustive_search_on_400_small_routes(self):
        rng = random.Random(273)
        for i in range(400):
            times = rng.sample(range(1, 21), rng.randint(0, 7))
            saves = [point(0, True, load=rng.randint(0, 2))]
            for t in times:
                existing = rng.random() < .20
                saves.append(point(t, existing, existing or rng.random() < .8, rng.randint(0, 6)))
            rng.shuffle(saves)
            failures = [dict(id=f"f{j}", at_s=rng.randint(1, 21), count=rng.randint(1, 10))
                        for j in range(rng.randint(1, 8))]
            plan = dict(name=f"Essai {i}", duration_s=21, max_retry_s=rng.randint(3, 16),
                        saves=saves, failures=failures)
            expected = brute(plan)
            r = checkpoints.audit(plan)
            proposal = r["proposal"]
            with self.subTest(case=i):
                if expected is None:
                    self.assertIsNone(proposal)
                else:
                    self.assertEqual((proposal["minimum_new"], proposal["weighted_retry_s"]), expected)
                    self.assertEqual(len(proposal["add"]), expected[0])
                    self.assertTrue(set(proposal["add"]) <= {s["id"] for s in saves
                                                           if s["safe"] and not s["existing"]})
                    self.assertEqual(measure(plan, proposal["add"]), expected[1])
                    self.assertEqual(sorted(set(proposal["add"]), key=lambda s: int(s[1:])), proposal["add"])

    def test_exact_costs_above_float_precision(self):
        bound = 1_000_000_000
        plan = dict(basic(), duration_s=bound, max_retry_s=bound, saves=[point(0, True)],
                    failures=[dict(id="fin", at_s=bound, count=bound), dict(id="début", at_s=1)])
        report = checkpoints.audit(plan)
        self.assertEqual(report["weighted_retry_s"], bound*bound+1)
        self.assertEqual(report["proposal"]["weighted_retry_s"], bound*bound+1)
        with self.assertRaises(ValueError):
            checkpoints.audit(dict(plan, duration_s=bound+1))

    def test_maximum_sizes(self):
        plan = dict(basic(), duration_s=1500, max_retry_s=1)
        plan["saves"] = [point(i, True) for i in range(1500)]
        plan["failures"] = [dict(id=str(n), at_s=1+(n % 1500)) for n in range(50_000)]
        self.assertEqual(checkpoints.audit(plan)["weighted_retry_s"], 50_000)
        with self.assertRaises(ValueError):
            checkpoints.audit(dict(plan, failures=plan["failures"]+[dict(id="extra", at_s=20)]))
        with self.assertRaises(ValueError):
            checkpoints.audit(dict(plan, saves=plan["saves"] + [point(1500)], duration_s=1501))

    def test_invalid_inputs(self):
        p = basic()
        for change in (dict(duration_s=False), dict(max_new=-1), dict(max_retry_s=0),
                       dict(match_route="bonus"), dict(saves=[point(0)]), dict(saves=[point(1, True)]),
                       dict(saves=p["saves"]+[point(4)]), dict(saves=p["saves"]+[point(10)]),
                       dict(saves=[dict(point(0, True), expected={"x": 1})]),
                       dict(saves=[dict(point(0, True), expected={"x": 1}, restored={"x": None})]),
                       dict(saves=[point(0, True), dict(point(3), expected={"x": 1}, restored={})]),
                       dict(failures=[]), dict(failures=[dict(id="x", at_s=0)]),
                       dict(failures=[dict(id="x", at_s=9, count=0)]),
                       dict(failures=[dict(id="x", at_s=1), dict(id="x", at_s=2)])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                checkpoints.audit(dict(p, **change))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "profil.json"
            cmd = [sys.executable, "scripts/checkpoints.py", str(target)]
            for data, code in ((dict(basic(), max_retry_s=10), 0), (basic(), 1), ({}, 2)):
                target.write_text(json.dumps(data), encoding="utf-8-sig")
                r = subprocess.run(cmd+["--json"], cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertIn("proposal", json.loads(r.stdout))
            target.write_text(json.dumps(basic()), encoding="utf-8")
            r = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertIn("p4", r.stdout)


if __name__ == "__main__":
    unittest.main()
