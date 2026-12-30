from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import coop


def sample():
    return json.loads((SKILL / "assets" / "coop.json").read_text(encoding="utf-8"))


def brute(stage, arrivals):
    """Énumérer les heures de contact sur une petite fenêtre en millisecondes."""
    first, last = stage["window_ms"]
    duration, sync = stage["hold_ms"], stage["sync_ms"]
    best = None
    windows = []
    for post, ready in zip(stage["posts"], arrivals):
        low, high = post.get("press_ms", [first, last])
        windows.append(range(max(low, ready, first), min(high, last)+1))
    for press in product(*windows):
        if max(press)-min(press) > sync:
            continue
        activation = [t+p.get("setup_ms", 0) for t, p in zip(press, stage["posts"])]
        end = max(activation)+duration
        if end > last or any(end-t > p.get("max_hold_ms", last) for t, p in zip(activation, stage["posts"])):
            continue
        if best is None or end < best:
            best = end
    return best


class Coop(unittest.TestCase):
    def test_reference_and_choice_affecting_next_stage(self):
        r = coop.audit(sample())
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["solution"]["finish_ms"], 11500)
        self.assertEqual(r["progress"][0]["positions"], 2)
        a, b = r["solution"]["stages"]
        self.assertEqual(a["assignments"][0]["actor"], "Iris")
        self.assertEqual(a["end_ms"], 7500)
        self.assertEqual(b["start_ms"], 10300)
        self.assertEqual(b["skew_ms"], 0)
        p = sample()
        p["stages"].pop()
        self.assertEqual(coop.audit(p)["solution"]["finish_ms"], 6000)

    def test_replay_solution(self):
        p = sample()
        r = coop.audit(p)
        positions = {a: v["start"] for a, v in p["actors"].items()}
        previous = 0
        for stage, event in zip(p["stages"], r["solution"]["stages"]):
            self.assertEqual(stage["id"], event["id"])
            self.assertEqual(event["end_ms"]-event["start_ms"], stage["hold_ms"])
            self.assertLessEqual(event["skew_ms"], stage["sync_ms"])
            self.assertLessEqual(event["end_ms"], stage["window_ms"][1])
            self.assertEqual(len({a["actor"] for a in event["assignments"]}), len(stage["posts"]))
            for post, a in zip(stage["posts"], event["assignments"]):
                self.assertIn(post["role"], p["actors"][a["actor"]]["roles"])
                self.assertEqual(a["path"][0], positions[a["actor"]])
                self.assertEqual(a["path"][-1], post["site"])
                self.assertGreaterEqual(a["departure_ms"], previous)
                self.assertGreaterEqual(a["press_ms"], a["arrival_ms"])
                self.assertEqual(a["active_ms"], a["press_ms"]+post.get("setup_ms", 0))
                self.assertLessEqual(a["active_ms"], event["start_ms"])
                self.assertLessEqual(event["end_ms"]-a["active_ms"], post.get("max_hold_ms", 99999))
                positions[a["actor"]] = a["site"]
            previous = event["end_ms"]

    def test_closed_on_deadline(self):
        p = sample()
        for limit, possible in ((11500, True), (11499, False)):
            p["stages"][1]["window_ms"][1] = limit
            r = coop.audit(p)
            self.assertEqual(r["possible"], possible)
            if not possible:
                self.assertEqual(r["issues"][0]["code"], "COOP_BLOCK")
                self.assertEqual(r["blocked_at"], "charge")
                self.assertIn("deadline", r["progress"][-1]["rejected"])

    def test_ally_late_or_no_skill(self):
        for change, code in (({"ready_ms": 4000}, "arrival"), ({"roles": []}, "role")):
            p = sample()
            p["actors"]["Iris"].update(change)
            r = coop.audit(p)
            self.assertFalse(r["possible"])
            self.assertIn(code, r["progress"][-1]["rejected"])

    def test_too_few_actors(self):
        p = sample()
        p["actors"].pop("Iris")
        r = coop.audit(p)
        self.assertEqual(r["blocked_at"], "sas")
        self.assertEqual(r["progress"][0]["rejected"], {"team": 1})

    def test_conditional_links(self):
        for change in ({"after": "charge"}, {"role": "soulever"}):
            p = sample()
            p["links"][2].update(change)
            r = coop.audit(p)
            self.assertFalse(r["possible"])
            self.assertIn("path", r["progress"][-1]["rejected"])

    def test_spare_partner_keeps_position(self):
        p = sample()
        p["actors"]["Fred"] = dict(start="quai", roles=[], speed_m_s=12)
        r = coop.audit(p)
        self.assertEqual(r["solution"]["finish_ms"], 11500)
        self.assertFalse(any(row["actor"] == "Fred" for stage in r["solution"]["stages"]
                             for row in stage["assignments"]))

    def test_shortest_path_and_upward_rounding(self):
        p = sample()
        p["links"].extend([dict(distance_m=1, **{"from": "bâbord", "to": "tribord"}, both=True, delay_ms=20)])
        d = coop.distances(p, p["actors"]["Noé"], "quai", set())
        self.assertEqual(d["bâbord"], (3354, ["quai", "tribord", "bâbord"]))
        self.assertNotIn("console", d)
        self.assertNotIn("quai", coop.distances(p, p["actors"]["Noé"], "bâbord", set()))

    def test_desynchronization(self):
        p = sample()
        p["stages"][1]["posts"][1]["max_hold_ms"] = 1349
        r = coop.audit(p)
        self.assertFalse(r["possible"])
        self.assertIn("sync", r["progress"][-1]["rejected"])
        p["stages"][1]["posts"][1]["max_hold_ms"] = 1350
        r = coop.audit(p)
        self.assertEqual(r["solution"]["stages"][1]["skew_ms"], 250)

    def test_hold_too_short(self):
        p = sample()
        p["stages"][1]["posts"][0]["max_hold_ms"] = 1199
        r = coop.audit(p)
        self.assertIn("hold", r["progress"][-1]["rejected"])

    def test_interrupt_without_false_negative(self):
        r = coop.audit(dict(sample(), max_states=1))
        self.assertFalse(r["complete"])
        self.assertIsNone(r["blocked_at"])
        self.assertIsNone(r["possible"])
        self.assertEqual(r["issues"][0]["code"], "SEARCH_LIMIT")

    def test_invalid_input(self):
        for field, update in (("links", {"distance_m": 1.5}), ("links", {"to": 42}),
                              ("links", {"after": "fantôme"}), ("links", {"after": []}),
                              ("stages", {"window_ms": [2, 1]}), ("stages", {"id": "charge"}),
                              ("stages", {"sync_ms": True}), ("stages", {"posts": []})):
            p = sample()
            p[field][0].update(update)
            with self.assertRaises(ValueError):
                coop.audit(p)
        p = sample()
        p["actors"]["Iris"]["speed_m_s"] = 0
        with self.assertRaises(ValueError):
            coop.audit(p)

    def test_exact_against_exhaustive_press_times(self):
        rand = random.Random(12)
        wins = 0
        for _ in range(1500):
            posts, arrivals = [], []
            for n in range(rand.randint(1, 4)):
                arrivals.append(rand.randint(0, 6))
                p = dict(setup_ms=rand.randint(0, 4), max_hold_ms=rand.randint(1, 9))
                if rand.random() < .6:
                    p["press_ms"] = [rand.randint(0, 4), rand.randint(4, 8)]
                posts.append(p)
            stage = dict(posts=posts, window_ms=[rand.randint(0, 4), 8], sync_ms=rand.randint(0, 4),
                         hold_ms=rand.randint(1, 4))
            actual, _ = coop.schedule(stage, arrivals)
            expected = brute(stage, arrivals)
            self.assertEqual(actual[1] if actual else None, expected, (stage, arrivals))
            if actual:
                wins += 1
                start, end, presses = actual
                self.assertLessEqual(max(presses)-min(presses), stage["sync_ms"])
                for post, press, arrival in zip(posts, presses, arrivals):
                    low, high = post.get("press_ms", [0, 8])
                    self.assertTrue(max(low, arrival, stage["window_ms"][0]) <= press <= high)
                    self.assertLessEqual(press+post["setup_ms"], start)
                    self.assertLessEqual(end, press+post["setup_ms"]+post["max_hold_ms"])
        self.assertGreater(wins, 100)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "équipage.json"
            for value, code in ((sample(), 0), (dict(sample(), links=[]), 1), ({}, 2)):
                path.write_text(json.dumps(value), encoding="utf-8")
                cmd = [sys.executable, str(SKILL / "scripts" / "coop.py"), str(path), "--json"]
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertTrue(json.loads(r.stdout)["complete"])
