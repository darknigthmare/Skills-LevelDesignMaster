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
import cover


def example():
    return json.loads((SKILL / "assets" / "cover.json").read_text(encoding="utf-8"))


def link(a, b, ms):
    return {"from": a, "to": b, "ms": ms}


def simple():
    return dict(name="Galerie", unit="case", dimensions=2, sample_ms=10, max_exposed_ms=100,
                max_travel_ms=100, start="A", exit="C", blocks={},
                threats={"orbe": dict(at=[0, 3], facing=[0, -1], fov_deg=90, range=4)},
                nodes={k: dict(at=[x, 0], stance="debout") for k, x in zip("ABC", (-2, 0, 2))},
                links=[link("A", "B", 31), link("B", "C", 69)])


def runs(bits):
    return max((len(list(g)) for value, g in itertools.groupby(bits) if value), default=0)


def segment(a, b, bits):
    return dict(link(a, b, len(bits)), prefix_ms=len(list(itertools.takewhile(bool, bits))),
                suffix_ms=len(list(itertools.takewhile(bool, reversed(bits)))),
                peak_ms=runs(bits), exposed_ms=sum(bits))


class Cover(unittest.TestCase):
    def test_example_protected_nodes_with_exposed_crossing(self):
        r = cover.audit(example())
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["fastest"]["peak_ms"], 2800)
        route = r["route"]
        self.assertEqual((route["peak_ms"], route["exposed_ms"], route["travel_ms"]), (550, 1500, 4600))
        crossing = route["segments"][2]
        self.assertEqual(crossing["peak_ms"], 550)
        self.assertFalse(r["points"][crossing["from"]]["threats"])
        self.assertFalse(r["points"][crossing["to"]]["threats"])
        self.assertEqual(route["segments"][-1]["carry_ms"], 475)
        self.assertIn("accroupi", cover.render(r))

    def test_time_eliminates_crouched_route(self):
        p = example()
        p["max_travel_ms"] = 4599
        r = cover.audit(p)
        self.assertEqual(r["issues"][0]["code"], "LONG_EXPOSURE")
        self.assertEqual(r["route"], r["fastest"])
        p["max_travel_ms"] = 2799
        r = cover.audit(p)
        self.assertEqual(r["issues"][0]["code"], "COVER_TIME")
        self.assertIsNone(r["route"])
        self.assertEqual(r["fastest"]["travel_ms"], 2800)

    def test_2d_carry_and_last_partial_step(self):
        p = simple()
        r = cover.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual([s["carry_ms"] for s in r["route"]["segments"]], [31, 100])
        p["max_exposed_ms"] = 99
        self.assertEqual(cover.audit(p)["issues"][0]["code"], "LONG_EXPOSURE")

    def test_distinct_threats_do_not_reset_the_peak(self):
        p = simple()
        p["threats"] = {name: dict(at=[x, 1], facing=[0, -1], fov_deg=120, range=2)
                        for name, x in (("lune", -1), ("soleil", 1))}
        r = cover.audit(p)
        self.assertEqual(r["points"]["A"]["threats"], ["lune"])
        self.assertEqual(r["points"]["C"]["threats"], ["soleil"])
        self.assertEqual(r["route"]["peak_ms"], 100)
        self.assertEqual(r["route"]["exposed_ms"], 100)

    def test_angle_range_and_obstacles(self):
        p = simple()
        for change in (dict(facing=[0, 1]), dict(range=2)):
            q = dict(p, threats={"orbe": dict(p["threats"]["orbe"], **change)})
            self.assertEqual(cover.audit(q)["route"]["peak_ms"], 0)
        p["blocks"] = {"mur": dict(box=[[-3, 1], [3, 2]])}
        self.assertEqual(cover.audit(p)["route"]["peak_ms"], 0)
        p["blocks"] = {"mur": dict(box=[[-1, 0], [-.5, 1]])}
        r = cover.audit(p)
        self.assertEqual(r["issues"][0]["code"], "NO_COVER_ROUTE")
        self.assertEqual(r["blocked_links"][0]["obstacles"], ["mur"])
        self.assertIsNone(r["fastest"])
        self.assertTrue(cover.render(r))

    def test_midpoint_inside_cone_and_alternate_route(self):
        p = simple()
        p["links"] = [link("A", "C", 10)]
        p["threats"]["orbe"]["fov_deg"] = 5
        self.assertEqual(cover.audit(p)["route"]["peak_ms"], 10)
        p["nodes"]["B"]["at"] = [0, -2]
        p["links"].extend([link("A", "B", 30), link("B", "C", 50), link("B", "A", 30)])
        p["blocks"] = {"mur": dict(box=[[-.1, -.1], [.1, .1]])}
        r = cover.audit(p)
        self.assertEqual(r["route"]["path"], ["A", "B", "C"])
        self.assertEqual(len(r["blocked_links"]), 1)
        self.assertFalse(r["issues"])

    def test_shorter_prefix_can_be_worse_at_a_junction(self):
        graph = {"A": [segment("A", "B", [1, 1]), segment("A", "D", [1, 1, 1])],
                 "B": [segment("B", "C", [1, 1])], "D": [segment("D", "B", [0])], "C": []}
        route = cover.search(simple(), graph)
        self.assertEqual(route["path"], ["A", "D", "B", "C"])
        self.assertEqual(route["peak_ms"], 3)
        self.assertEqual(cover.search(simple(), graph, fastest=True)["peak_ms"], 4)

    def test_compare_to_exhaustive_paths(self):
        rng = random.Random(307)
        for _ in range(80):
            plan = dict(simple(), exit=6, start=0, max_travel_ms=rng.randint(1, 20))
            graph = {k: [] for k in range(7)}
            paths = {k: [] for k in graph}
            paths[0].append([])
            for a, b in itertools.combinations(graph, 2):
                if rng.random() < .5:
                    bits = [rng.randrange(2) for _ in range(rng.randint(1, 7))]
                    graph[a].append(segment(a, b, bits))
                    paths[b].extend([prev+bits for prev in paths[a]])
            best = min(((runs(seq), len(seq)) for seq in paths[6] if len(seq) <= plan["max_travel_ms"]),
                       default=None)
            route = cover.search(plan, graph)
            self.assertEqual(best, (route["peak_ms"], route["travel_ms"]) if route else None)

    def test_bad_input_and_bounds(self):
        for change in (dict(max_travel_ms=True), dict(sample_ms=0), dict(threats={}),
                       dict(nodes=[]), dict(start="C"), dict(links=[link("A", "Z", 50)]),
                       dict(links=[link("A", "B", 2)]*2), dict(links=[link("A", "B", 1_000_000_000)]),
                       dict(blocks={"opaque": dict(box=[[0, 0], [1, 1]])})):
            with self.assertRaises(ValueError):
                cover.audit(dict(simple(), **change))
        for bad in ([1], [1, float("nan")], [True, 1]):
            p = simple()
            p["nodes"]["A"]["at"] = bad
            with self.assertRaises(ValueError):
                cover.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "abris.json"
            for target, code in ((4600, 0), (4500, 1), (-1, 2)):
                p = dict(example(), max_travel_ms=target)
                path.write_text(json.dumps(p), encoding="utf-8-sig")
                cmd = [sys.executable, str(SKILL / "scripts" / "cover.py"), str(path), "--json"]
                result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, code, result.stderr)
                if code < 2:
                    self.assertEqual(json.loads(result.stdout), cover.audit(p))
                else:
                    self.assertIn("invalide", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
