from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import cardturns


def fixture(asset="cardturns"):
    return json.loads((SKILL / f"assets/{asset}.json").read_text(encoding="utf-8"))


def small():
    return dict(name="Réserve", deck={"A": dict(count=2, cost=1)}, hand={"A": 2}, initial={"unités": 0},
                rules={"A": dict(gain={"unités": 1})}, turns=[dict(mana=2, min_plays=2)])


class CardTurns(unittest.TestCase):
    def test_asset_matches_opening_scenario(self):
        plan = fixture()
        saved, source = deepcopy(plan), fixture("openings")
        self.assertEqual(source["deck"], plan["deck"])
        self.assertEqual(source["hand"], sum(plan["hand"].values()))
        self.assertEqual(source["draws"], sum(sum(t.get("draw", {}).values()) for t in plan["turns"]))
        r = cardturns.audit(plan)
        self.assertEqual(plan, saved)
        self.assertEqual(r, cardturns.audit(plan))
        self.assertEqual(r["status"], "within_model")
        self.assertTrue(r["possible"] and r["complete"])
        self.assertEqual(r["first"]["legal"], ["éclaireur"])
        self.assertCountEqual(r["first"]["affordable"], ["outil", "éclaireur"])
        self.assertEqual([len(t["plays"]) for t in r["solution"]], [1, 2, 1])
        last = r["solution"][-1]
        self.assertEqual(last["start"]["legal"], ["renfort"])
        self.assertEqual(last["end"]["stock"], {"alliés": 3, "barques": 1, "menaces": 0, "parades": 1})
        self.assertIn("plafond", last["start"]["blocked"]["outil"][0])
        self.assertIn("menaces", last["start"]["blocked"]["réponse"][0])

    def test_affordable_but_no_target(self):
        p = dict(fixture(), hand={"outil": 2, "réponse": 1, "renfort": 2})
        r = cardturns.audit(p)
        self.assertEqual(r["issues"][0]["code"], "NO_LEGAL_PLAY")
        self.assertEqual(r["first"]["affordable"], ["outil"])
        self.assertEqual(r["first"]["legal"], [])
        self.assertEqual(r["turns"][0]["dead_starts"], 1)
        self.assertEqual(r["failure"][0]["missing"], {"plays": 1, "stock": {}})
        self.assertFalse(r["possible"])
        self.assertIsNone(r["solution"])

    def test_mutually_exclusive_goals(self):
        p = fixture()
        p["turns"][1]["mana"] = 2
        r = cardturns.audit(p)
        self.assertEqual(r["issues"][0]["code"], "TURN_GOAL")
        self.assertEqual(len(r["failure"]), 2)
        self.assertTrue(r["failure"][1]["missing"]["stock"])
        self.assertCountEqual(r["turns"][1]["legal"], ["outil", "réponse"])
        self.assertEqual(r["turns"][1]["ends"], 0)

    def test_unlock_in_same_turn_and_pay_before_refund(self):
        p = small()
        p["deck"]["B"] = dict(count=1, cost=2)
        p["rules"]["B"] = dict(needs={"unités": 1}, gain={"unités": 2})
        p["rules"]["A"]["mana_gain"] = 2
        p["hand"] = {"A": 1, "B": 1}
        p["turns"][0]["mana"] = 1
        r = cardturns.audit(p)
        self.assertEqual(r["first"]["legal"], ["A"])
        self.assertEqual(r["turns"][0]["playable"], ["A", "B"])
        self.assertEqual([play["mana"] for play in r["solution"][0]["plays"]], [2, 0])
        p["turns"][0]["mana"] = 0
        self.assertEqual(cardturns.audit(p)["first"]["legal"], [])

    def test_usage_limit_resets_per_turn(self):
        p = small()
        p["rules"]["A"]["max_per_turn"] = 1
        r = cardturns.audit(p)
        self.assertEqual(r["issues"][0]["code"], "TURN_GOAL")
        self.assertIn("limite par tour", r["failure"][0]["end"]["blocked"]["A"])
        p["turns"] = [dict(mana=2, min_plays=1)] * 2
        self.assertTrue(cardturns.audit(p)["possible"])
        p["turns"][1] = dict(mana=0, min_plays=1)
        self.assertFalse(cardturns.audit(p)["possible"])

    def test_free_plays_use_real_copies_and_draws(self):
        p = small()
        p["deck"]["A"]["cost"] = 0
        p["hand"] = {"A": 1}
        p["turns"] = [dict(mana=0, min_plays=1), dict(mana=0, min_plays=1)]
        self.assertFalse(cardturns.audit(p)["possible"])
        p["turns"][1]["draw"] = {"A": 1}
        r = cardturns.audit(p)
        self.assertEqual(r["solution"][-1]["end"]["hand"], {})
        self.assertEqual(r["solution"][-1]["end"]["stock"], {"unités": 2})

    def test_precondition_and_payment_share_initial_stock(self):
        p = small()
        p["initial"]["unités"] = 1
        p["rules"]["A"] = dict(needs={"unités": 1}, cost={"unités": 1})
        p["turns"][0]["min_plays"] = 1
        r = cardturns.audit(p)
        self.assertEqual(r["solution"][0]["end"]["stock"], {"unités": 0})
        self.assertEqual(r["solution"][0]["end"]["legal"], [])

    def test_can_pass_or_play_beyond_first_objective(self):
        p = small()
        p["turns"] = [dict(mana=2), dict(mana=2, min_plays=2)]
        r = cardturns.audit(p)
        self.assertEqual(r["solution"][0]["plays"], [])
        self.assertEqual(r["turns"][1]["dead_starts"], 1)
        self.assertEqual(r["turns"][1]["starts"], 3)
        p["turns"] = [dict(mana=2, min_plays=1), dict(mana=0, goal={"unités": 2})]
        self.assertEqual(len(cardturns.audit(p)["solution"][0]["plays"]), 2)

    def test_partial_proof_and_budget(self):
        p = small()
        r = cardturns.audit(dict(p, max_states=2))
        self.assertEqual(r["issues"][0]["code"], "SEARCH_LIMIT")
        self.assertFalse(r["complete"])
        self.assertIsNone(r["possible"])
        self.assertTrue(cardturns.audit(dict(p, max_states=3))["complete"])
        p["turns"][0]["min_plays"] = 1
        r = cardturns.audit(dict(p, max_states=2))
        self.assertFalse(r["complete"])
        self.assertTrue(r["possible"])
        self.assertEqual(len(r["solution"][0]["plays"]), 1)

    def test_against_unmerged_play_orders(self):
        rng = random.Random(26)
        for _ in range(50):
            hand = list("AABBC")
            mana, goal = rng.randint(0, 6), rng.randint(1, 5)
            cost = {k: rng.randint(0, 3) for k in "ABC"}
            p = dict(name="Canal", hand={"A": 2, "B": 2, "C": 1}, initial={"x": 0, "y": 0},
                     deck={k: dict(count=hand.count(k), cost=v) for k, v in cost.items()},
                     rules={"A": dict(gain={"x": 1}), "B": dict(cost={"x": 1}, gain={"y": 2}),
                            "C": dict(needs={"x": 1}, gain={"y": 1}, mana_gain=1)},
                     turns=[dict(mana=mana, goal={"y": goal})])
            best = 0
            for order in permutations(hand):
                remaining, x, y = mana, 0, 0
                for key in order:
                    if cost[key] > remaining or (key != "A" and x == 0):
                        break
                    remaining -= cost[key]
                    if key == "A":
                        x += 1
                    elif key == "B":
                        x -= 1
                        y += 2
                    else:
                        y += 1
                        remaining += 1
                    best = max(best, y)
            with self.subTest(mana=mana, goal=goal, cost=cost):
                self.assertIs(cardturns.audit(p)["possible"], best >= goal)

    def test_invalid_inputs(self):
        for args in ({"turns": []}, {"turns": [{"mana": 1}]}, {"turns": small()["turns"] * 13},
                     {"rules": {}}, {"limits": {"x": 1}}, {"initial": {}}, {"max_states": True},
                     {"deck": {"A": dict(count=501, cost=0)}}, {"hand": {"B": 1}},
                     {"hand": {"A": True}}, {"hand": {"A": 0}}, {"hand": {"A": 3}},
                     {"deck": {"A": dict(count=41, cost=0)}, "hand": {"A": 41}}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                cardturns.audit(dict(small(), **args))
        for args in ({"mana": -1}, {"set": {"unités": 2}}, {"goal": {"x": 1}}, {"min_plays": False},
                     {"draw": {"A": 1}}, {"draw": {"B": 1}}):
            p = small()
            p["limits"] = {"unités": 1}
            p["turns"][0].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                cardturns.audit(p)
        for args in ({"mana_gain": False}, {"needs": {"x": 1}}, {"gain": {}}, {"max_per_turn": 0}):
            p = small()
            p["rules"]["A"].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                cardturns.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duel.json"
            for data, code in ((fixture(), 0), (dict(small(), max_states=1), 1), ({}, 2)):
                path.write_text(json.dumps(data), encoding="utf-8")
                option = [] if code == 0 else ["--json"]
                p = subprocess.run([sys.executable, "scripts/cardturns.py", str(path), *option],
                                   cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(p.returncode, code, p.stderr)
                if code == 0:
                    self.assertIn("éclaireur", p.stdout)
                elif code == 1:
                    self.assertEqual(json.loads(p.stdout), cardturns.audit(data))
                else:
                    self.assertIn("Entrée invalide", p.stderr)
                    self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
