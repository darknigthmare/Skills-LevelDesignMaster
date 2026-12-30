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
import objectives


def example():
    return json.loads((SKILL / "assets" / "objectives.json").read_text(encoding="utf-8"))


def brute_force(plan):
    """Toutes les affectations complètes, sans fusion des états intermédiaires."""
    goals, sites = plan["goals"], plan["sites"]
    valid = []
    for path in itertools.product(*(g["candidates"] for g in goals)):
        if len(set(path)) != len(path):
            continue
        moved = [(g, s) for g, s in zip(goals, path) if g["current"] != s]
        if any(g.get("fixed") for g, _ in moved):
            continue
        zones = [sites[k]["zone"] for k in path]
        if plan.get("change_zone", True) and any(x == y for x, y in zip(zones, zones[1:])):
            continue
        for key, rule in plan["routes"].items():
            at = [0] + [sites[k]["at_ms"].get(key) for k in path] + [rule["end_ms"]]
            if None in at or not all(rule["min_gap_ms"] <= b-a <= rule["max_gap_ms"]
                                     for a, b in zip(at, at[1:])):
                break
        else:
            valid.append((len(moved), sum(g["candidates"][k] for g, k in moved), path))
    return min(valid, default=None)


def codes(report):
    return {i["code"] for i in report["issues"]}


class Objectives(unittest.TestCase):
    def test_exact_reference_includes_last_leg(self):
        r = objectives.audit(example())
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["proposal"]["cost"], 0)
        self.assertEqual(r["proposal"]["changes"], [])
        self.assertEqual(r["proposal"]["layout"], r["current"])
        self.assertEqual(r["current"][-1]["gaps_ms"], {"découverte": 97000, "direct": 48000})
        self.assertIn("atelier → écluse → ponton", objectives.render(r))

    def test_cheapest_common_correction(self):
        p = example()
        p["goals"][1]["current"] = "console"
        r = objectives.audit(p)
        self.assertEqual(r["status"], "review")
        self.assertIn("GOAL_ZONE", codes(r))
        self.assertEqual(r["proposal"]["changes"], [dict(goal="Dériver", old="console", new="écluse")])
        self.assertEqual(r["proposal"]["cost"], 2)
        p["goals"][1]["current"] = r["proposal"]["changes"][0]["new"]
        self.assertFalse(objectives.audit(p)["issues"])

    def test_missing_site_on_fast_route(self):
        p = example()
        p["goals"][1].update(current="balcon")
        r = objectives.audit(p)
        self.assertIn("GOAL_MISSED_PATH", codes(r))
        self.assertIsNone(r["current"][1]["gaps_ms"]["direct"])
        self.assertIsNone(r["current"][2]["gaps_ms"]["direct"])
        self.assertEqual(r["proposal"]["moves"], 1)

    def test_non_movable_incompatible_site(self):
        p = example()
        p["goals"][1].update(current="console", fixed=True, candidates={"écluse": 2})
        r = objectives.audit(p)
        self.assertTrue({"UNFIT_SITE", "NO_GOAL_LAYOUT"} <= codes(r))
        self.assertIsNone(r["proposal"])
        self.assertEqual(r["blocked_at"], "Dériver")
        self.assertIn("Dériver", objectives.render(r))

    def test_budget_keeps_proposal(self):
        p = example()
        p["max_moves"] = 0
        p["goals"][1].update(current="console")
        r = objectives.audit(p)
        self.assertIn("GOAL_BUDGET", codes(r))
        self.assertEqual(r["proposal"]["moves"], 1)

    def test_fixed_route_ends_in_impossible_gap(self):
        p = example()
        p["routes"]["direct"]["end_ms"] = 192000
        self.assertFalse(objectives.audit(p)["issues"])
        p["routes"]["direct"]["end_ms"] += 1
        r = objectives.audit(p)
        self.assertEqual(r["blocked_at"], "Fin")
        self.assertEqual(codes(r), {"GOAL_GAP", "NO_GOAL_LAYOUT"})

    def test_change_zone_only_relaxes_adjacent_area(self):
        p = example()
        p["sites"]["écluse"]["zone"] = "zone sèche"
        self.assertEqual(codes(objectives.audit(p)), {"GOAL_ZONE"})
        p["change_zone"] = False
        self.assertFalse(objectives.audit(p)["issues"])
        p["sites"]["écluse"]["at_ms"]["direct"] = 40000
        self.assertEqual(codes(objectives.audit(p)), {"GOAL_GAP"})

    def test_stable_tie_break_and_no_cost_for_unchanged(self):
        p = example()
        p["goals"][1].update(current="console", candidates={"écluse": 2, "treuil": 2})
        p["goals"][0]["candidates"]["atelier"] = 90
        proposal = objectives.audit(p)["proposal"]
        self.assertEqual(proposal["changes"][0]["new"], "treuil")
        self.assertEqual(proposal["cost"], 2)

    def test_random_layouts_against_every_assignment(self):
        rng = random.Random(1601)
        outcomes = set()
        for _ in range(250):
            keys = list("ABCDEF")
            routes = {route: dict(end_ms=25, min_gap_ms=rng.randint(1, 4), max_gap_ms=rng.randint(8, 24))
                      for route in ["direct", "normal"]}
            sites = {k: dict(zone=rng.choice("xyz"), at_ms={r: rng.randint(1, 24) for r in routes
                                                           if rng.random() < .9}) for k in keys}
            goals = [dict(id=str(n), current=rng.choice(keys), fixed=rng.random() < .12,
                          candidates={k: rng.randint(0, 5) for k in rng.sample(keys, rng.randint(2, 5))})
                     for n in range(rng.randint(1, 4))]
            p = dict(name="Test", goals=goals, routes=routes, sites=sites, change_zone=rng.choice([True, False]))
            expected = brute_force(p)
            proposal = objectives.audit(p)["proposal"]
            actual = None if proposal is None else (
                proposal["moves"], proposal["cost"], tuple(v["site"] for v in proposal["layout"][:-1]))
            self.assertEqual(expected, actual, p)
            outcomes.add(expected is not None)
        self.assertEqual(outcomes, {True, False})

    def test_invalid_inputs(self):
        for change in (lambda p: p.update(max_moves=-1),
                       lambda p: p.update(change_zone=0),
                       lambda p: p.update(routes={}),
                       lambda p: p["routes"]["direct"].update(min_gap_ms=0),
                       lambda p: p["routes"]["direct"].update(max_gap_ms=29000),
                       lambda p: p["sites"]["ponton"]["at_ms"].update(direct=180000),
                       lambda p: p["goals"][1].update(id="Alimenter"),
                       lambda p: p["goals"][1].update(fixed=1),
                       lambda p: p["goals"][1].update(candidates={"absent": 2}),
                       lambda p: p["goals"][1].update(candidates={"écluse": True})):
            p = example()
            change(p)
            with self.assertRaises(ValueError):
                objectives.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            src = Path(root) / "écluse.json"
            def invoke():
                return subprocess.run([sys.executable, str(SKILL / "scripts/objectives.py"), str(src), "--json"],
                                      capture_output=True, encoding="utf-8")
            p = example()
            for code in (0, 1):
                src.write_text(json.dumps(p), encoding="utf-8-sig")
                run = invoke()
                self.assertEqual(run.returncode, code, run.stderr)
                self.assertEqual(json.loads(run.stdout), objectives.audit(p))
                p["goals"][1]["current"] = "console"
            src.write_text('{"name":0,"name":1}', encoding="utf-8")
            self.assertEqual(invoke().returncode, 2)
