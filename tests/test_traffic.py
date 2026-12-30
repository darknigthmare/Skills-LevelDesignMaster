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
import traffic


def example():
    return json.loads((SKILL / "assets" / "traffic.json").read_text(encoding="utf-8"))


def actor(path, start=0, **extra):
    return dict(kind="animate", radius=.5, path=path, start_ms=start, **extra)


def plan(a, b, dim=2, clearance=0):
    return dict(name="Galerie", unit="m", dimensions=dim, clearance=clearance, actors={"A": a, "B": b})


class Traffic(unittest.TestCase):
    def test_example_crossing_and_repair(self):
        p = example()
        ok = traffic.audit(p)
        self.assertEqual(ok["status"], "within_model")
        self.assertEqual(ok["closest"]["at_ms"], 2300)
        self.assertAlmostEqual(ok["closest"]["gap"], math.hypot(.9, .9)-.85)
        p["actors"]["chariot"]["start_ms"] = 1000
        r = traffic.audit(p)
        self.assertEqual(r["issues"][0]["code"], "TRAFFIC_COLLISION")
        self.assertEqual(r["conflicts"][0]["at_ms"], 2000)
        self.assertEqual(r["proposal"]["offset_ms"], 600)
        self.assertEqual(r["tested"], 2)
        self.assertEqual(r["proposal"]["closest"], ok["closest"])
        self.assertEqual(p["actors"]["chariot"]["start_ms"], 1000)

    def test_no_contact_before_or_after_presence(self):
        p = plan(actor([[0, 0, 0], [1, 0, 0]]), actor([[0, 0, 0], [1, 1, 0]], 2))
        r = traffic.audit(p)
        self.assertIsNone(r["closest"])
        self.assertFalse(r["issues"])
        self.assertIn("Aucune présence", traffic.render(r))
        p["actors"]["A"]["present_ms"] = [0, 3]
        self.assertEqual(traffic.audit(p)["closest"]["at_ms"], 2)

    def test_only_shared_instant(self):
        p = plan(actor([[0, -3, 0], [10, 0, 0]]), actor([[0, 0, 0], [10, 3, 0]], 10))
        self.assertEqual(traffic.audit(p)["conflicts"][0]["at_ms"], 10)

    def test_overpass_3d(self):
        p = plan(actor([[0, 1, 0, 0], [10, -1, 0, 0]]), actor([[0, 0, -1, 1.5], [10, 0, 1, 1.5]]), 3, .5)
        result = traffic.audit(p)
        self.assertFalse(result["issues"])
        self.assertEqual(result["closest"]["at_ms"], 5)
        p["clearance"] = .6
        self.assertEqual(traffic.audit(p)["issues"][0]["code"], "TRAFFIC_GAP")

    def test_parallel_and_stationary(self):
        p = plan(actor([[0, 0, 0], [10, 10, 0]]), actor([[0, 0, 1], [10, 10, 1]]))
        r = traffic.audit(p)
        self.assertEqual(r["closest"]["at_ms"], 0)
        self.assertFalse(r["issues"])
        p["actors"]["A"]["path"] = [[0, 2.25, 1], [10, 2.25, 1]]
        self.assertAlmostEqual(traffic.audit(p)["closest"]["at_ms"], 2.25)

    def test_reject_repair_that_creates_a_second_collision(self):
        p = plan(actor([[0, -2, 0], [100, 2, 0]], 100, starts_ms=[200, 300]),
                 actor([[0, 0, -2], [100, 0, 2]], 100))
        p["actors"]["C"] = actor([[0, 0, -2], [100, 0, 2]], 200)
        r = traffic.audit(p)
        self.assertEqual(r["tested"], 2)
        self.assertEqual(r["proposal"]["start_ms"], 300)
        self.assertGreater(r["proposal"]["closest"]["gap"], 0)
        p["actors"]["A"]["start_ms"] = 300
        self.assertFalse(traffic.audit(p)["issues"])

    def test_present_while_waiting(self):
        p = plan(actor([[0, 0, 0], [5, 1, 0]], 5, starts_ms=[20], present_ms=[0, 30]),
                 actor([[0, 0, 0], [5, 0, 0]], 5))
        r = traffic.audit(p)
        self.assertIsNone(r["proposal"])
        self.assertEqual(r["issues"][-1]["code"], "TRAFFIC_UNRESOLVED")

    def test_one_repair_cannot_fix_independent_collisions(self):
        p = plan(actor([[0, 0, 0], [5, 0, 0]], starts_ms=[10]), actor([[0, 0, 0], [5, 0, 0]]))
        p["actors"].update(C=actor([[0, 7, 0], [5, 7, 0]], starts_ms=[10]),
                           D=actor([[0, 7, 0], [5, 7, 0]]))
        r = traffic.audit(p)
        self.assertIsNone(r["proposal"])
        self.assertEqual(len(r["conflicts"]), 2)

    def test_departure_before_initial_time(self):
        p = plan(actor([[0, 0, 0], [5, 0, 0]], start=12, starts_ms=[1, 6, 18]),
                 actor([[0, 0, 0], [5, 0, 0]], 12))
        self.assertEqual(traffic.audit(p)["proposal"]["offset_ms"], -6)

    def test_dense_independent_sampling(self):
        rng = random.Random(231)
        for dim in (2, 3):
            for _ in range(50):
                def point():
                    return [rng.uniform(-8, 8) for _ in range(dim)]
                a, b, c, d = (point() for _ in range(4))
                p = plan(actor([[0, *a], [100, *b]]), actor([[0, *c], [100, *d]]), dim)
                exact = traffic.audit(p)["closest"]
                def dist(t):
                    return math.sqrt(sum(((1-t)*(x-z) + t*(y-w))**2 for x, y, z, w in zip(a, b, c, d)))
                sampled = min(dist(k/500) for k in range(501))
                error = (math.dist(a, b) + math.dist(c, d))/1000 + 1e-10
                self.assertAlmostEqual(dist(exact["at_ms"]/100), exact["distance"])
                self.assertLessEqual(exact["distance"], sampled+1e-10)
                self.assertLessEqual(sampled, exact["distance"]+error)

    def test_invalid_inputs(self):
        for changes in (dict(radius=False), dict(start_ms=-1), dict(path=[[1, 0, 0], [5, 1, 1]]),
                        dict(path=[[0, 0, 0], [0, 1, 1]]), dict(path=[[0, 1, 1, 0], [1, 1, 1, 0]]),
                        dict(path=[[0, 0, 0], [1, float("nan"), 1]]), dict(present_ms=[800, 3700]),
                        dict(starts_ms=[100, 100]), dict(kind=""), dict(starts_ms="1"), dict(extra=1)):
            p = example()
            p["actors"]["chariot"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                traffic.audit(p)

    def test_cli(self):
        p = example()
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "route.json"
            for start, code in ((1600, 0), (1000, 1), (-1, 2)):
                p["actors"]["chariot"]["start_ms"] = start
                data.write_text(json.dumps(p), encoding="utf-8")
                cmd = [sys.executable, str(SKILL / "scripts" / "traffic.py"), str(data), "--json"]
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertEqual(json.loads(r.stdout), traffic.audit(p))
                else:
                    self.assertNotIn("Traceback", r.stderr)
