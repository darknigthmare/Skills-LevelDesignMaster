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
import extraction


def simple():
    return dict(name="Départ", min_margin_s=0, players={"P": dict(ready_s=0, travel_s={"A": 1})},
                exits={"A": dict(open_s=1, close_s=10, hold_s=4, capacity=1)})


def codes(report):
    return {i["code"] for i in report["issues"]}


class Extraction(unittest.TestCase):
    def test_example(self):
        plan = json.loads((SKILL / "assets" / "extraction.json").read_text(encoding="utf-8"))
        report = extraction.audit(plan)
        self.assertFalse(report["issues"])
        self.assertEqual(report["assigned"], 3)
        self.assertEqual(report["minimum_margin_s"], 4)
        self.assertEqual(report["assignment"]["Ada"]["exit"], "treuil")
        self.assertEqual(report["assignment"]["Basile"]["exit"], "bac")
        self.assertEqual(report["assignment"]["Chloé"]["wait_s"], 9)
        for k, s in report["assignment"].items():
            self.assertEqual(s["finish_s"], plan["players"][k]["ready_s"] + s["travel_s"]
                             + s["wait_s"] + s["hold_s"])

    def test_exact_close_is_too_late(self):
        p = simple()
        p["players"]["P"]["ready_s"] = 5
        report = extraction.audit(p)
        self.assertEqual(codes(report), {"NO_WINDOW", "LOCAL_OPTIONS"})
        self.assertEqual(report["possible"], 0)
        self.assertIsNone(report["minimum_margin_s"])
        p["players"]["P"]["ready_s"] = 4.999
        p["min_margin_s"] = .001
        self.assertFalse(extraction.audit(p)["issues"])
        p["min_margin_s"] = .002
        self.assertEqual(codes(extraction.audit(p)), {"TIGHT_WINDOWS", "LOCAL_OPTIONS"})

    def test_overlap_and_touching_blocks_reset_hold(self):
        p = simple()
        p["exits"]["A"].update(close_s=20, interruptions=[[7, 8], [5, 6], [6, 7], [5, 6]])
        p["players"]["P"]["interruptions"] = {"A": [[7, 10]]}
        s = extraction.audit(p)["assignment"]["P"]
        self.assertEqual((s["start_s"], s["finish_s"], s["wait_s"]), (10, 14, 9))

    def test_slot_outside_window(self):
        p = simple()
        p["exits"]["A"].update(open_s=3, interruptions=[[0, 3], [10, 13]])
        self.assertEqual(extraction.audit(p)["assignment"]["P"]["start_s"], 3)
        p["exits"]["A"]["interruptions"] = [[0, 11]]
        self.assertIn("NO_WINDOW", codes(extraction.audit(p)))

    def test_later_start_better_margin(self):
        p = simple()
        p["exits"]["A"].update(close_s=18, interruptions=[[6, 7]])
        report = extraction.audit(p)
        self.assertEqual(report["minimum_margin_s"], 7)
        times = report["players"]["P"]["routes"]["A"]["windows"]
        self.assertEqual([x["finish_s"] for x in times], [5, 11])
        self.assertEqual(report["assignment"]["P"]["finish_s"], 11)

    def test_hall_conflict_even_with_enough_total_seats(self):
        p = simple()
        p["exits"]["B"] = dict(p["exits"]["A"], capacity=3)
        p["players"]["Q"] = dict(ready_s=0, travel_s={"A": 2})
        p["players"]["R"] = dict(ready_s=0, travel_s={"A": 1, "B": 2})
        report = extraction.audit(p)
        self.assertEqual(codes(report), {"SEAT_CONFLICT"})
        self.assertEqual(report["bottleneck"], dict(players=["P", "Q"], exits=["A"], seats=1, shortage=1))
        self.assertEqual(report["assigned"], 2)
        p["required"] = 2
        report = extraction.audit(p)
        self.assertFalse(report["issues"])
        self.assertEqual(len(report["unassigned"]), 1)

    def test_maximum_minimum_margin(self):
        p = simple()
        p["exits"]["B"] = dict(p["exits"]["A"])
        p["players"]["Q"] = dict(ready_s=0, travel_s={"A": 2, "B": 5})
        p["players"]["P"]["travel_s"]["B"] = 3
        report = extraction.audit(p)
        self.assertEqual(report["minimum_margin_s"], 3)
        self.assertEqual(report["assignment"]["P"]["exit"], "B")
        self.assertEqual(report["assignment"]["Q"]["exit"], "A")

    def test_no_route_is_not_impossible_for_others(self):
        p = simple()
        p["players"]["Q"] = dict(ready_s=0, travel_s={})
        p["required"] = 1
        self.assertEqual(codes(extraction.audit(p)), {"LOCAL_OPTIONS"})
        p["min_choices"] = 0
        self.assertFalse(codes(extraction.audit(p)))

    def test_multiple_slots_same_location_count_once(self):
        p = simple()
        p.update(min_choices=2)
        p["exits"]["A"].update(close_s=18, interruptions=[[6, 7]])
        self.assertEqual(codes(extraction.audit(p)), {"LOCAL_OPTIONS"})

    def test_against_exhaustive_assignments(self):
        rng = random.Random(36)
        for _ in range(90):
            p = simple()
            p["exits"] = {k: dict(open_s=0, close_s=12, hold_s=1, capacity=rng.randint(1, 2))
                          for k in "ABC"}
            p["players"] = {k: dict(ready_s=0, travel_s={
                n: rng.randint(1, 12) for n in "ABC" if rng.random() < .75}) for k in "PQRS"}
            p["min_margin_s"] = rng.randint(0, 4)
            scores = []
            for assignment in itertools.product("ABC-", repeat=4):
                if any(assignment.count(k) > v["capacity"] for k, v in p["exits"].items()):
                    continue
                margins = [11-p["players"][k]["travel_s"].get(n, 12)
                           for k, n in zip("PQRS", assignment) if n != "-"]
                if all(m > 0 and m >= p["min_margin_s"] for m in margins):
                    scores.append((len(margins), min(margins, default=0)))
            result = extraction.audit(p)
            self.assertEqual(max(scores), (result["assigned"], result["minimum_margin_s"] or 0))
            if result["bottleneck"]:
                self.assertEqual(result["bottleneck"]["shortage"], 4-result["assigned"])

    def test_reject_bad_inputs(self):
        p = simple()
        for change in (dict(required=2), dict(required=0), dict(min_margin_s=True),
                       dict(min_choices=.25), dict(players=[]), dict(exits={})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                extraction.audit(dict(p, **change))
        for change in (dict(open_s=10), dict(hold_s=-1), dict(close_s=float("inf")), dict(capacity=0),
                       dict(interruptions=[[2, 1]]), dict(interruptions=[[1, 1]]), dict(hold_s=.0001)):
            data = simple()
            data["exits"]["A"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                extraction.audit(data)
        for change in (dict(ready_s=-1), dict(travel_s={"B": 1}), dict(interruptions={"B": [[2, 4]]})):
            data = simple()
            data["players"]["P"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                extraction.audit(data)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            filename = Path(root) / "épreuve.json"
            for margin, code in ((1, 0), (12, 1), (-1, 2)):
                filename.write_text(json.dumps(dict(simple(), min_margin_s=margin)), encoding="utf-8")
                run = subprocess.run([sys.executable, "scripts/extraction.py", str(filename), "--json"],
                                     cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code < 2:
                    self.assertIn("assignment", json.loads(run.stdout))
                self.assertNotIn("Traceback", run.stderr)


if __name__ == "__main__":
    unittest.main()
