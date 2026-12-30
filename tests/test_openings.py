from collections import Counter
from copy import deepcopy
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import openings


def small():
    return dict(name="Duel", deck={"A": dict(count=1, cost=0), "B": dict(count=2, cost=3)},
                hand=1, goals={"départ": {"any_of": [{"A": 1}]}})


def enumerate_cards(plan):
    """Chaque exemplaire physique reçoit un numéro, y compris les cartes identiques."""
    deck = [key for key, group in plan["deck"].items() for _ in range(group["count"])]
    ids = frozenset(range(len(deck)))
    starts = [frozenset(cards) for cards in combinations(ids, plan["hand"])]
    policy = plan["policy"]
    results = {key: [Fraction(0)] * 3 for key in plan["goals"]}
    changed = Fraction(0)

    def cost(i):
        return plan["deck"][deck[i]]["cost"]

    def hit(cards, key):
        have = Counter(deck[i] for i in cards)
        return any(all(have[k] >= n for k, n in cond.items()) for cond in plan["goals"][key]["any_of"])

    def add(cards, stage, weight):
        for key in results:
            if hit(cards, key):
                results[key][stage] += weight

    for hand in starts:
        weight = Fraction(1, len(starts))
        add(hand, 0, weight)
        revised = [hand]
        if policy["mode"] == "redraw" and not hit(hand, policy["keep"]):
            revised = starts
            changed += weight
        if policy["mode"] == "swap" and min(map(cost, hand)) > policy["max_cost"]:
            swaps = [(hand - {old}) | {new} for old in hand for new in ids - hand
                     if cost(old) == max(map(cost, hand)) and cost(new) <= policy["max_cost"]]
            if swaps:
                revised = swaps
                changed += weight
        for kept in revised:
            p = weight / len(revised)
            add(kept, 1, p)
            draws = list(combinations(ids - kept, plan["draws"]))
            for drawn in draws:
                add(kept.union(drawn), 2, p / len(draws))
    return changed, results


class Openings(unittest.TestCase):
    def test_asset_is_reproducible(self):
        p = json.loads((SKILL / "assets/openings.json").read_text(encoding="utf-8"))
        initial = deepcopy(p)
        r = openings.audit(p)
        self.assertEqual(p, initial)
        self.assertEqual(r, openings.audit(p))
        self.assertEqual(r["status"], "within_model")
        self.assertEqual((r["cards"], r["hand"], r["draws"]), (30, 5, 2))
        self.assertEqual(r["outcomes"]["Ouverture économique"]["exact"][1:], ["1", "1"])

    def test_against_physical_card_enumeration(self):
        p = dict(name="Départ", hand=3, draws=2,
                 deck={"a": dict(count=2, cost=0), "b": dict(count=1, cost=1),
                       "c": dict(count=1, cost=3), "d": dict(count=2, cost=5), "e": dict(count=2, cost=5)},
                 goals={"jouable": {"any_of": [{"a": 1}, {"b": 1}]},
                        "paire": {"any_of": [{"d": 2}, {"e": 2}, {"d": 1, "e": 1}]},
                        "réponse": {"any_of": [{"a": 1, "e": 1}, {"c": 1, "b": 1}]},
                        "double": {"any_of": [{"a": 2}, {"b": 2}]}})
        for policy in (dict(mode="none"), dict(mode="redraw", keep="réponse"), dict(mode="swap", max_cost=1)):
            with self.subTest(policy=policy):
                p["policy"] = policy
                changed, expected = enumerate_cards(p)
                r = openings.audit(p)
                self.assertAlmostEqual(r["changed_pct"], float(changed * 100))
                for key, values in expected.items():
                    self.assertEqual([Fraction(s) for s in r["outcomes"][key]["exact"]], values)
                    for stage, value in zip(("raw_pct", "opening_pct", "final_pct"), values):
                        self.assertAlmostEqual(r["outcomes"][key][stage], float(value * 100))

    def test_defaults_and_draw_without_replacement(self):
        p = small()
        r = openings.audit(p)
        self.assertEqual((r["draws"], r["policy"], r["changed_pct"]), (0, "none", 0))
        for count, expected in ((0, "1/3"), (1, "2/3"), (2, "1")):
            r = openings.audit(dict(p, draws=count))
            self.assertEqual(r["outcomes"]["départ"]["exact"], ["1/3", "1/3", expected])

    def test_redraw_once_after_reshuffle(self):
        p = dict(small(), hand=1, draws=1, policy=dict(mode="redraw", keep="départ"))
        r = openings.audit(p)
        self.assertAlmostEqual(r["changed_pct"], 200 / 3)
        self.assertEqual(r["outcomes"]["départ"]["exact"], ["1/3", "5/9", "7/9"])

    def test_swap_returns_discard_to_deck(self):
        p = dict(small(), policy=dict(mode="swap", max_cost=0), draws=2)
        p["goals"]["fin"] = {"any_of": [{"B": 2}]}
        r = openings.audit(p)
        self.assertAlmostEqual(r["changed_pct"], 200 / 3)
        self.assertEqual(r["outcomes"]["départ"]["exact"], ["1/3", "1", "1"])
        self.assertEqual(r["outcomes"]["fin"]["exact"], ["0", "0", "1"])

    def test_empty_family_and_impossible_condition(self):
        p = dict(small(), policy=dict(mode="swap", max_cost=0))
        p["deck"]["A"]["count"] = 0
        p["goals"]["départ"].update(min_open_pct=.01, min_pct=.01)
        r = openings.audit(p)
        self.assertEqual(r["changed_pct"], 0)
        self.assertEqual(r["outcomes"]["départ"]["exact"], ["0", "0", "0"])
        self.assertCountEqual([issue["code"] for issue in r["issues"]], ["OPENING", "DRAW"])

    def test_threshold_uses_exact_probability(self):
        p = small()
        p["goals"]["départ"].update(min_open_pct=33.33334, min_pct=33.33333)
        self.assertEqual([i["code"] for i in openings.audit(p)["issues"]], ["OPENING"])
        p["deck"]["B"]["count"] = 1
        p["goals"]["départ"].update(min_open_pct=50, min_pct=50)
        self.assertFalse(openings.audit(p)["issues"])

    def test_maximum_sizes_and_excess(self):
        p = dict(small(), hand=500)
        p["deck"] = {str(i): dict(count=1, cost=0) for i in range(24)}
        p["deck"]["0"]["count"] = 477
        p["goals"] = {k: {"any_of": [{k: 1}] * 32} for k in p["deck"]}
        r = openings.audit(p)
        self.assertTrue(all(v["exact"] == ["1", "1", "1"] for v in r["outcomes"].values()))
        for key, extra in (("deck", {"25": dict(count=0, cost=1)}), ("goals", {"25": {"any_of": [{"0": 1}]}}),
                           ("deck", {"0": dict(count=478, cost=1)}), ("goals", {"0": {"any_of": [{"0": 1}] * 33}})):
            q = deepcopy(p)
            q[key].update(extra)
            with self.subTest(key=key, extra=extra), self.assertRaises(ValueError):
                openings.audit(q)

    def test_budget_counts_swaps_and_draws(self):
        with patch.object(openings, "MAX_WORK", 2):
            self.assertFalse(openings.audit(small())["issues"])
            for p in (dict(small(), draws=1), dict(small(), policy=dict(mode="swap", max_cost=0))):
                with self.assertRaises(ValueError):
                    openings.audit(p)
        with patch.object(openings, "MAX_WORK", 1), self.assertRaises(ValueError):
            openings.audit(small())

    def test_invalid_inputs(self):
        for args in ({"hand": 0}, {"hand": True}, {"draws": -1}, {"draws": 3}, {"deck": {}},
                     {"goals": {}}, {"deck": {"A": dict(count=0, cost=0)}},
                     {"deck": {"A": dict(count=1.5, cost=1)}}, {"deck": {"A": dict(count=1, cost=-1)}},
                     {"name": " "}, {"debug": 1}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                openings.audit(dict(small(), **args))
        for policy in ({"mode": "redo"}, {"mode": "swap"}, {"mode": "swap", "max_cost": False},
                       {"mode": "none", "keep": "départ"}, {"mode": "redraw", "keep": "inconnu"}):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                openings.audit(dict(small(), policy=policy))
        for criteria in ([], [{}], [{"C": 1}], [{"A": 0}], [{"B": True}], [{"A": 501}]):
            with self.subTest(criteria=criteria), self.assertRaises(ValueError):
                openings.audit(dict(small(), goals={"départ": {"any_of": criteria}}))
        for value in (101, -1, float("nan"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                p = small()
                p["goals"]["départ"]["min_pct"] = value
                openings.audit(p)

    def test_cli(self):
        p = small()
        p["goals"]["départ"]["min_open_pct"] = 100
        checks = [(json.dumps(small()), 0), (json.dumps(p), 1), ('{"hand":1,"hand":2}', 2)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pioche.json"
            for data, code in checks:
                path.write_text(data, encoding="utf-8")
                option = [] if code == 0 else ["--json"]
                result = subprocess.run([sys.executable, "scripts/openings.py", str(path), *option],
                                        cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, code, result.stderr)
                if code == 0:
                    self.assertIn("départ", result.stdout)
                    self.assertIn("33.333", result.stdout)
                elif code == 1:
                    self.assertEqual(json.loads(result.stdout), openings.audit(p))
                else:
                    self.assertIn("Clé JSON répétée", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
