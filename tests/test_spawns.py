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
import spawns


def example():
    return json.loads((SKILL / "assets" / "spawns.json").read_text(encoding="utf-8"))


def codes(plan):
    return {i["code"] for i in spawns.audit(plan)["issues"]}


class Spawns(unittest.TestCase):
    def test_sample(self):
        report = spawns.audit(example())
        self.assertEqual(report["status"], "within_model")
        self.assertFalse(report["issues"])
        self.assertEqual(report["goals"]["prise du pont"]["gap_s"], 0.5)
        self.assertEqual(report["goals"]["soin"]["gap_s"], 0)
        blue = report["spawns"]["saule"]
        self.assertEqual(blue["danger"]["path"], ["est", "escalier", "pont", "rampe"])
        self.assertEqual(blue["danger"]["vulnerable_s"], 8.5)
        self.assertEqual(blue["arrivals"]["soin"]["site"], "canal")

    def test_missing_profile_and_direction(self):
        plan = example()
        plan["links"][2]["s"] = {"léger": 2}
        plan["links"][3] = {"from": "halle", "to": "est", "s": 3}
        result = spawns.audit(plan)
        self.assertEqual(codes(plan), {"NO_ACCESS", "BOTTLENECK"})
        self.assertFalse(result["goals"]["soin"]["complete"])
        self.assertIsNone(result["goals"]["soin"]["gap_s"])
        self.assertIsNone(result["spawns"]["granit"]["arrivals"]["soin"])
        self.assertIsNone(result["spawns"]["saule"]["danger"])

    def test_balanced_means_still_catch_weak_start(self):
        plan = example()
        p = plan["spawns"]
        p["saule"]["ready_s"] = 0
        p["copie"] = dict(p["saule"], ready_s=1)
        plan["goals"].pop("soin")
        result = spawns.audit(plan)
        goal = result["goals"]["prise du pont"]
        self.assertEqual(goal["teams"]["vert"]["times_s"], [5, 6])
        self.assertEqual(goal["profiles"]["lourd"]["times_s"], [5.5])
        self.assertEqual(goal["gap_s"], 1)
        self.assertEqual(codes(plan), {"START_GAP"})

    def test_observed_exposure_vs_protection(self):
        plan = example()
        p = plan["spawns"]
        p["saule"].update(ready_s=1, fire_from=["est"])
        p["granit"]["fire_s"] = 0.2
        self.assertIn("EARLY_HIT", codes(plan))
        p["saule"]["protection_s"] = 6
        risk = spawns.audit(plan)["spawns"]["saule"]["danger"]
        self.assertEqual((risk["exposed_s"], risk["vulnerable_s"]), (0, 6))
        self.assertNotIn("EARLY_HIT", codes(plan))
        p["saule"]["fire_from"] = []
        self.assertIsNone(spawns.audit(plan)["spawns"]["saule"]["danger"])

    def test_no_team_damage(self):
        plan = example()
        plan["spawns"]["ami"] = dict(plan["spawns"]["saule"], node="canal", exits=["ouest"])
        self.assertEqual(spawns.audit(plan)["spawns"]["saule"]["danger"]["rival"], "granit")

    def test_early_and_late(self):
        plan = example()
        plan["goals"]["prise du pont"].update(min_s=5.1, max_s=5.4)
        self.assertEqual(codes(plan), {"EARLY_ACCESS", "LATE_ACCESS"})

    def test_two_doors_one_bottleneck(self):
        graph = {"S": {"A": 1, "B": 1}, "A": {"K": 1}, "B": {"K": 1}, "K": {"X": 1, "Y": 1}}
        spawn = dict(node="S", local=["A", "B", "K"], exits=["X", "Y"])
        self.assertEqual(len(spawns.escapes(graph, spawn, 2)), 1)

    def test_flow_redirects_first_path_to_rescue_second(self):
        graph = {"S": {"A": 1, "B": 1}, "A": {"X": 2, "Y": 3}, "B": {"X": 1}}
        spawn = dict(node="S", local=["A", "B"], exits=["X", "Y"])
        paths = spawns.escapes(graph, spawn, 2)
        self.assertEqual({tuple(r["path"]) for r in paths}, {("S", "A", "Y"), ("S", "B", "X")})
        self.assertEqual(sorted(r["travel_s"] for r in paths), [.002, .004])

    def test_random_exit_flow_against_exhaustive_paths(self):
        rng = random.Random(37)
        spawn = dict(node="S", local=["A", "B", "C"], exits=["X", "Y", "Z"])
        for _ in range(90):
            graph = {a: {b: 1 for b in "SABCXYZ" if a != b and rng.random() < .32}
                     for a in "SABCXYZ"}
            pending, paths = [["S"]], []
            while pending:
                path = pending.pop()
                if path[-1] in spawn["exits"]:
                    paths.append(set(path[1:]))
                    continue
                pending.extend(path + [b] for b in graph[path[-1]] if b not in path)
            possible = max(size for size in range(4) if any(
                len(set().union(*subset)) == sum(map(len, subset))
                for subset in itertools.combinations(paths, size)))
            routes = spawns.escapes(graph, spawn, 3)
            self.assertEqual(len(routes), possible)
            used = set()
            for r in routes:
                self.assertFalse(used & set(r["path"][1:]))
                used.update(r["path"][1:])

    def test_reject_bad_inputs(self):
        for bad in (dict(team=""), dict(team="gris"), dict(node="lieu inexistant"), dict(exits=["rampe"]*2),
                    dict(local=["canal"]), dict(fire_s=.0001), dict(ready_s=False), dict(fire_from=[[]])):
            plan = example()
            plan["spawns"]["saule"].update(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                spawns.audit(plan)
        for link in (dict(s=0), dict(s={"autre": 1}), dict(s={}), dict(both=1)):
            plan = example()
            plan["links"][0].update(link)
            with self.subTest(link=link), self.assertRaises(ValueError):
                spawns.audit(plan)
        plan = example()
        plan["links"].append({"from": "rampe", "to": "ouest", "s": 2})
        with self.assertRaises(ValueError):
            spawns.audit(plan)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            data = example()
            filename = Path(root) / "départs.json"
            for code, update in ((0, {}), (1, {"min_safe_s": 9}), (2, {"min_exits": False})):
                data.update(update)
                filename.write_text(json.dumps(data), encoding="utf-8-sig")
                run = subprocess.run([sys.executable, "scripts/spawns.py", str(filename), "--json"],
                                     cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code < 2:
                    self.assertIn("spawns", json.loads(run.stdout))
                self.assertNotIn("Traceback", run.stderr)


if __name__ == "__main__":
    unittest.main()
