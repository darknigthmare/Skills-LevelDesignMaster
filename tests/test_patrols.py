import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import patrols


def example():
    return json.loads((SKILL / "assets" / "patrols.json").read_text(encoding="utf-8"))


def single():
    return dict(name="Passage", horizon_ms=14, min_margin_ms=0,
                patrols={"robot": dict(period_ms=6, offset_ms=4, watch={"A": [[1, 4]]})},
                route=[dict(zone="A", duration_ms=3)])


def instants(windows):
    return {t for a, b in windows for t in range(a, b+1)}


def brute_force(plan):
    """Simuler chaque milliseconde avec les mêmes attentes pour chaque décalage testé."""
    starts, robust, best = set(), set(), None
    route = plan["route"]
    for waits in itertools.product(*(range(s.get("refuge_ms", 0)+1) for s in route)):
        valid = set()
        for start in range(plan["horizon_ms"]):
            t, danger = start, False
            for wait, step in zip(waits, route):
                t += wait
                for m in range(t, t+step["duration_ms"]):
                    for guard in plan["patrols"].values():
                        phase = (m-guard["offset_ms"]) % guard["period_ms"]
                        if any(a <= phase < b for a, b in guard["watch"].get(step["zone"], [])):
                            danger = True
                t += step["duration_ms"]
            if not danger and t <= plan["horizon_ms"]:
                valid.add(start)
        starts.update(valid)
        for t in valid:
            m = 0
            while t-m-1 in valid and t+m+1 in valid:
                m += 1
            if m >= plan["min_margin_ms"]:
                robust.add(t)
            best = m if best is None else max(best, m)
    return starts, robust, best


class Patrols(unittest.TestCase):
    def test_example(self):
        r = patrols.audit(example())
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["starts_ms"], [[0, 1000]])
        self.assertEqual(r["robust_starts_ms"], [[500, 500]])
        self.assertEqual(r["max_margin_ms"], 500)
        self.assertEqual((r["active_ms"], r["solution"]["wait_ms"]), (5000, 2000))
        self.assertEqual(r["solution"]["finish_ms"], 7500)
        self.assertEqual([s["entry_ms"] for s in r["solution"]["steps"]], [500, 4000, 5500])
        self.assertIn("2000", patrols.render(r))

    def test_local_openings_do_not_guarantee_sync(self):
        p = example()
        p["route"][1]["refuge_ms"] = 999
        r = patrols.audit(p)
        self.assertTrue(all(s["free_starts_ms"] for s in r["sections"]))
        self.assertIsNone(r["solution"])
        self.assertEqual(r["issues"][0]["code"], "PATROL_SYNC")
        self.assertTrue(patrols.render(r))
        p["route"][1]["refuge_ms"] = 1000
        r = patrols.audit(p)
        self.assertEqual(r["starts_ms"], [[1000, 1000]])
        self.assertEqual(r["max_margin_ms"], 0)
        self.assertEqual(r["issues"][0]["code"], "PATROL_MARGIN")

    def test_margin_keeps_wait_constant(self):
        p = example()
        p["route"][1]["refuge_ms"] = 1750
        r = patrols.audit(p)
        self.assertEqual(r["starts_ms"], [[250, 1000]])
        self.assertEqual(r["max_margin_ms"], 375)
        self.assertEqual(r["solution"]["wait_ms"], 1750)
        self.assertEqual(r["robust_starts_ms"], [])

    def test_cycle_before_zero_and_touching_boundaries(self):
        r = patrols.audit(single())
        self.assertEqual(r["starts_ms"], [[2, 2], [8, 8]])
        self.assertFalse(r["issues"])

    def test_watches_merge_and_repeat(self):
        p = single()
        p["patrols"]["lune"] = dict(period_ms=6, watch={"A": [[4, 6], [1, 4]]})
        r = patrols.audit(p)
        self.assertEqual(r["issues"][0]["code"], "PATROL_BLOCK")
        self.assertIsNone(r["max_margin_ms"])
        self.assertEqual(r["sections"][0]["watchers"], ["lune", "robot"])

    def test_horizon_and_unwatched_zone(self):
        p = single()
        p["route"].insert(0, dict(zone="B", duration_ms=2))
        self.assertEqual(patrols.audit(p)["starts_ms"], [[0, 0], [6, 6]])
        p["horizon_ms"] = 4
        self.assertEqual(patrols.audit(p)["issues"][0]["code"], "SHORT_HORIZON")

    def test_compare_to_tick_simulation(self):
        rng = random.Random(1902)
        for _ in range(90):
            p = single()
            p["min_margin_ms"] = rng.randint(0, 3)
            p["route"] = [dict(zone=k, duration_ms=rng.randint(1, 3)) for k in ("A", "B", "A")]
            for s in p["route"][1:]:
                s["refuge_ms"] = rng.randint(0, 3)
            for k, zone in (("robot", "A"), ("lune", "B")):
                period = rng.randint(4, 14)
                a = rng.randrange(period)
                p["patrols"][k] = dict(period_ms=period, offset_ms=rng.randrange(period),
                                       watch={zone: [[a, rng.randint(a+1, period)]]})
            r = patrols.audit(p)
            self.assertEqual((instants(r["starts_ms"]), instants(r["robust_starts_ms"]),
                              r["max_margin_ms"]), brute_force(p), p)

    def test_reject_bad_inputs_and_unbounded_work(self):
        for change in (dict(period_ms=True), dict(watch={"A": [[4, 4]]}), dict(watch={"B": [[0, 1]]}),
                       dict(offset_ms=6), dict(watch={"A": [[1, 7]]}), dict(zones=[])):
            p = single()
            p["patrols"]["robot"].update(change)
            with self.assertRaises(ValueError):
                patrols.audit(p)
        p = single()
        p["route"][0]["refuge_ms"] = 3
        with self.assertRaises(ValueError):
            patrols.audit(p)
        with self.assertRaises(ValueError):
            patrols.audit(dict(single(), horizon_ms=1_000_000))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ronde.json"
            for target, code in ((500, 0), (501, 1), (-1, 2)):
                p = dict(example(), min_margin_ms=target)
                path.write_text(json.dumps(p), encoding="utf-8")
                cmd = [sys.executable, str(SKILL / "scripts" / "patrols.py"), str(path), "--json"]
                result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, code, result.stderr)
                if code < 2:
                    self.assertEqual(json.loads(result.stdout), patrols.audit(p))
                else:
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertIn("invalide", result.stderr)
