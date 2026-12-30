import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import rhythm


def example():
    return json.loads((SKILL / "assets" / "rhythm.json").read_text(encoding="utf-8"))


def basic():
    hand = dict(buttons=["A", "B"], reset_ms=0, step_ms=0)
    return dict(name="Commandes", early_ms=0, late_ms=0, profiles={
        "simple": dict(reaction_ms=0, display_ms=0, input_ms=0, jitter_ms=0,
                       hands={"left": hand, "right": dict(hand)})},
        events=[dict(id="a", button="A", at_ms=20, cue_ms=1),
                dict(id="b", button="B", at_ms=22, cue_ms=2)])


def enumerate_margin(plan):
    """Toutes les heures et mains sur une séquence miniature, y compris les poses tardives."""
    player = plan["profiles"]["simple"]
    hands = player["hands"]
    inputs = []
    for event in plan["events"]:
        times = range(max(0, event["at_ms"]-plan["early_ms"]-player["input_ms"]),
                      event["at_ms"] + plan["late_ms"] - player["input_ms"] + 1)
        inputs.append([(side, t) for side, h in hands.items() if event["button"] in h["buttons"]
                       and event.get("hand", side) == side for t in times])
    best = None
    for attempt in itertools.product(*inputs):
        jitter = float("inf")
        for i, (side, t) in enumerate(attempt):
            e, h = plan["events"][i], hands[side]
            if t < e["cue_ms"] + player["display_ms"] + player["reaction_ms"]:
                break
            delta = t + player["input_ms"] - e["at_ms"]
            jitter = min(jitter, plan["early_ms"] + delta, plan["late_ms"] - delta)
            if i:
                same = e["at_ms"] == plan["events"][i-1]["at_ms"]
                if (same and t != attempt[i-1][1]) or (not same and t <= attempt[i-1][1]):
                    break
            history = [(plan["events"][n], at) for n, (s, at) in enumerate(attempt[:i])]
            if any(k["button"] == e["button"] and at+k.get("hold_ms", 0) >= t for k, at in history):
                break
            previous = [(k, at) for (k, at), (s, _) in zip(history, attempt[:i]) if s == side]
            if previous:
                k, at = previous[-1]
                width = abs(h["buttons"].index(k["button"])-h["buttons"].index(e["button"]))
                if t <= at or t < at+k.get("hold_ms", 0)+h["reset_ms"]+h["step_ms"]*width:
                    break
        else:
            extra = jitter - player["jitter_ms"]
            if extra >= 0:
                best = max(best or 0, extra)
    return best


class Rhythm(unittest.TestCase):
    def test_reference(self):
        r = rhythm.audit(example())
        self.assertEqual((r["events"], r["groups"]), (6, 5))
        self.assertFalse(r["issues"])
        self.assertEqual(r["profiles"]["Clavier"]["margin_ms"], 37)
        self.assertEqual(r["profiles"]["Manette"]["margin_ms"], 25)
        for profile in r["profiles"].values():
            actions = profile["assignments"]
            self.assertEqual(actions[0]["hand"], "right")
            self.assertEqual(actions[2]["at_ms"], actions[3]["at_ms"])
        self.assertIn("droite", rhythm.render(r))

    def test_forced_hand(self):
        p = example()
        p["events"][0]["hand"] = "left"
        r = rhythm.audit(p)
        self.assertTrue(all(i["code"] == "RHYTHM_BUSY" for i in r["issues"]))
        self.assertEqual(r["profiles"]["Manette"]["blocked_at"], "armer")
        self.assertIn("blocage", rhythm.render(r))

    def test_press_and_hold_cannot_be_bypassed_by_switching_hands(self):
        p = basic()
        p["events"][0].update(hand="left", hold_ms=2)
        p["events"][1].update(hand="right", button="A")
        self.assertEqual(rhythm.audit(p)["issues"][0]["code"], "RHYTHM_BUSY")
        p["events"][1]["at_ms"] += 1
        self.assertFalse(rhythm.audit(p)["issues"])

    def test_same_hand_switching_needs_time(self):
        p = basic()
        hands = p["profiles"]["simple"]["hands"]
        del hands["right"]
        hands["left"].update(step_ms=2, reset_ms=1)
        self.assertEqual(rhythm.audit(p)["issues"][0]["code"], "RHYTHM_BUSY")
        p["late_ms"] = 1
        self.assertFalse(rhythm.audit(p)["issues"])

    def test_chord_and_side(self):
        p = basic()
        p["events"][1].update(at_ms=20, button="A")
        self.assertEqual(rhythm.audit(p)["issues"][0]["code"], "RHYTHM_CHORD")
        p["events"][1].update(button="B", hand="right")
        p["events"][0].update(hand="right")
        self.assertEqual(rhythm.audit(p)["issues"][0]["code"], "RHYTHM_SIDE")
        del p["profiles"]["simple"]["hands"]["right"]
        self.assertEqual(rhythm.audit(p)["issues"][0]["code"], "RHYTHM_CHORD")

    def test_latency_and_deadline(self):
        p = basic()
        p["profiles"]["simple"].update(display_ms=5, input_ms=6, reaction_ms=8)
        self.assertFalse(rhythm.audit(p)["issues"])
        p["profiles"]["simple"]["display_ms"] += 1
        result = rhythm.audit(p)
        self.assertEqual(result["issues"][0]["code"], "RHYTHM_CUE")
        self.assertIn("1 ms", result["issues"][0]["detail"])

    def test_jitter_window(self):
        p = basic()
        p.update(early_ms=1, late_ms=4)
        p["profiles"]["simple"]["jitter_ms"] = 3
        self.assertEqual(rhythm.audit(p)["issues"][0]["code"], "RHYTHM_MARGIN")
        p["late_ms"] = 5
        profile = rhythm.audit(p)["profiles"]["simple"]
        self.assertEqual(profile["margin_ms"], 0)
        self.assertEqual(profile["assignments"][0]["received_ms"], 22)

    def test_random_commands_against_exhaustive_integer_schedules(self):
        rng = random.Random(4809)
        for _ in range(140):
            p = basic()
            p.update(early_ms=rng.randrange(3), late_ms=rng.randrange(3))
            player = p["profiles"]["simple"]
            player.update(display_ms=rng.randrange(2), input_ms=rng.randrange(2),
                          reaction_ms=rng.randrange(2), jitter_ms=rng.randrange(2))
            for hand in player["hands"].values():
                hand.update(reset_ms=rng.randrange(3), step_ms=rng.randrange(3))
            p["events"] = []
            at = 3
            for i in range(rng.randrange(2, 5)):
                at += rng.randrange(3)
                e = dict(id=str(i), button=rng.choice("AB"), at_ms=at,
                         cue_ms=rng.randrange(at+1), hold_ms=rng.randrange(4))
                if rng.randrange(3) == 1:
                    e.update(hand=rng.choice(["left", "right"]))
                p["events"].append(e)
            self.assertEqual(rhythm.audit(p)["profiles"]["simple"]["margin_ms"], enumerate_margin(p), p)

    def test_bounded_work(self):
        with patch.object(rhythm, "MAX_WORK", 1):
            with self.assertRaises(ValueError):
                rhythm.audit(example())

    def test_invalid_inputs(self):
        for mutate in (lambda p: p.update(profiles={}), lambda p: p.update(events=[]),
                       lambda p: p["profiles"]["simple"].update(display_ms=True),
                       lambda p: p["profiles"]["simple"]["hands"]["left"].update(buttons=["A", "A"]),
                       lambda p: p["events"][0].update(hold_ms=-1),
                       lambda p: p["events"][1].update(id="a"),
                       lambda p: p["events"][1].update(at_ms=18),
                       lambda p: p["events"][1].update(hand="pied"),
                       lambda p: p["events"][1].update(cue_ms=100)):
            p = basic()
            mutate(p)
            with self.assertRaises(ValueError):
                rhythm.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            src = Path(root) / "épreuve.json"
            def invoke():
                return subprocess.run([sys.executable, str(SKILL / "scripts/rhythm.py"), str(src), "--json"],
                                      capture_output=True, encoding="utf-8")
            p = example()
            for code in (0, 1):
                src.write_text(json.dumps(p), encoding="utf-8-sig")
                run = invoke()
                self.assertEqual(run.returncode, code, run.stderr)
                self.assertEqual(json.loads(run.stdout), rhythm.audit(p))
                p["events"][0]["hand"] = "left"
            src.write_text('{"name":0,"name":1}', encoding="utf-8")
            self.assertEqual(invoke().returncode, 2)
