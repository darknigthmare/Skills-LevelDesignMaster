import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import campaign


def example():
    return json.loads((SKILL / "assets" / "campaign.json").read_text(encoding="utf-8"))


def route(key, duration, **fields):
    return dict(id=key, active_s=duration, **fields)


def story(*choices, **fields):
    chapters = [dict(id=str(n), routes=list(routes)) for n, routes in enumerate(choices)]
    return dict(name="Les serres", min_s=10, max_s=20, chapters=chapters, **fields)


def codes(r):
    return {i["code"] for i in r["issues"]}


def enumerate_story(plan):
    """Explorer chaque séquence jouable, y compris les impasses, sans fusionner les gains."""
    paths, traps, used = {}, set(), set()

    def visit(path, inventory, fixed, missing):
        if len(path) == len(plan["chapters"]):
            paths[path] = (fixed, missing)
            return
        chapter = plan["chapters"][len(path)]
        choices = [r for r in chapter["routes"] if inventory.issuperset(r.get("needs", []))]
        if not choices:
            traps.add((path, chapter["id"]))
        for r in choices:
            used.add(r["id"])
            visit(path+(r["id"],), inventory.union(r.get("grants", [])),
                  fixed+(r["active_s"] or 0), missing+int(r["active_s"] is None))

    visit((), set(plan.get("initial", [])), 0, 0)
    return paths, traps, used


class Campaign(unittest.TestCase):
    def test_islands_match_only_compatible_choices(self):
        plan = example()
        r = campaign.audit(plan)
        self.assertEqual(r["status"], "within_model")
        self.assertEqual((r["chapters"], r["complete"], r["pending"]), (4, 2, 0))
        self.assertEqual((r["shortest"]["s"], r["longest"]["s"]), (2155, 2350))
        self.assertEqual(r["shortest"]["route"][1:3], ["Chantier naval", "Entrer par les quais"])
        self.assertEqual(r["longest"]["route"][1:3], ["Balise des pilotes", "Naviguer dans la brume"])
        self.assertEqual((r["side"], r["side_known_s"], r["side_unknown"]), (2, 550, 0))
        self.assertIn("2155", campaign.render(r))
        self.assertEqual(json.loads(json.dumps(r, allow_nan=False)), r)

    def test_side_quests_cannot_fill_gaps_or_create_overruns(self):
        p = story([route("A", 9), route("B", 21)], side=[route("C", 100), route("D", None)])
        r = campaign.audit(p)
        self.assertEqual(codes(r), {"CAMPAIGN_SHORT", "CAMPAIGN_LONG"})
        self.assertEqual((r["pending"], r["side_known_s"], r["side_unknown"]), (0, 100, 1))
        p.update(min_s=9, max_s=21)
        self.assertFalse(campaign.audit(p)["issues"])

    def test_one_trapped_branch_and_one_survivor(self):
        p = story([route("A", 4), route("B", 5, grants=["clef"])], [route("C", 5, needs=["clef"])])
        r = campaign.audit(p)
        self.assertEqual(codes(r), {"CHAPTER_TRAP"})
        self.assertEqual(r["trap"], dict(after=["A"], blocked_at="1"))
        self.assertEqual(r["shortest"], dict(route=["B", "C"], s=10))
        self.assertEqual(r["unused"], [])
        p["initial"] = ["clef"]
        r = campaign.audit(p)
        self.assertEqual((r["trap"], r["complete"]), (None, 2))
        self.assertEqual(codes(r), {"CAMPAIGN_SHORT"})

    def test_mutually_exclusive_prerequisites(self):
        p = story([route("A", 1, grants=["a"]), route("B", 1, grants=["b"])],
                  [route("C", 10, needs=["a", "b"])], [route("D", None)])
        r = campaign.audit(p)
        self.assertEqual(codes(r), {"CHAPTER_TRAP", "UNUSED_ROUTE", "CAMPAIGN_BLOCKED"})
        self.assertEqual(r["unused"], ["C", "D"])
        self.assertEqual((r["complete"], r["pending"]), (0, 0))
        self.assertIsNone(r["longest"])
        self.assertFalse(r["gaps"])
        self.assertTrue(campaign.render(r))

    def test_unknown_durations_do_not_become_zero(self):
        r = campaign.audit(story([route("A", 3)], [route("B", None)], [route("C", None)]))
        self.assertIsNone(r["shortest"])
        self.assertEqual(codes(r), {"UNBUDGETED"})
        self.assertEqual(r["gaps"], [dict(route=["A", "B", "C"], fixed_s=3, missing=2,
                                          min_average_s=3.5, max_average_s=8.5)])
        self.assertIn("3.5", campaign.render(r))
        r = campaign.audit(story([route("A", 19)], [route("B", None)], [route("C", None)]))
        self.assertEqual(codes(r), {"UNBUDGETED", "CAMPAIGN_LONG"})
        self.assertEqual(r["gaps"][0]["max_average_s"], .5)

    def test_mixed_paths_keep_extremes_per_unknown_count(self):
        p = story([route("A", 3), route("B", 12), route("C", None)],
                  [route("D", 7), route("E", None)])
        r = campaign.audit(p)
        self.assertEqual((r["complete"], r["pending"]), (2, 4))
        self.assertEqual((r["shortest"]["s"], r["longest"]["s"]), (10, 19))
        self.assertEqual({(g["missing"], g["fixed_s"]) for g in r["gaps"]}, {(1, 3), (1, 12), (2, 0)})
        self.assertEqual(codes(r), {"UNBUDGETED"})

    def test_against_all_paths_in_small_stories(self):
        rng = random.Random(2101)
        for _ in range(120):
            p = story(initial=["base"])
            available = ["base"]
            for i in range(rng.randint(1, 5)):
                variants, new = [], []
                for j in range(rng.randint(1, 3)):
                    key = f"{i}-{j}"
                    needs = rng.sample(available, rng.randint(0, min(len(available), 2)))
                    grants = [key] if rng.randrange(3) else []
                    variants.append(route(key, rng.choice([None, 1, 2, 6, 8, 11]), needs=needs, grants=grants))
                    new.extend(grants)
                p["chapters"].append(dict(id=str(i), routes=variants))
                available.extend(new)
            paths, traps, used = enumerate_story(p)
            r = campaign.audit(p)
            fixed = [t for t, missing in paths.values() if not missing]
            self.assertEqual((r["complete"], r["pending"]), (len(fixed), len(paths)-len(fixed)), p)
            declared = {v["id"] for c in p["chapters"] for v in c["routes"]}
            self.assertEqual(r["unused"], sorted(declared-used))
            self.assertEqual(bool(traps), bool(r["trap"]))
            if traps:
                self.assertIn((tuple(r["trap"]["after"]), r["trap"]["blocked_at"]), traps)
            for key, extreme in (("shortest", min), ("longest", max)):
                if fixed:
                    self.assertEqual(r[key]["s"], extreme(fixed))
                    self.assertEqual(paths[tuple(r[key]["route"])], (extreme(fixed), 0))
                else:
                    self.assertIsNone(r[key])
            for gap in r["gaps"]:
                self.assertEqual(paths[tuple(gap["route"])], (gap["fixed_s"], gap["missing"]))
            expected = set()
            for n in {n for _, n in paths.values() if n}:
                times = [t for t, m in paths.values() if m == n]
                expected.update([(min(times), n), (max(times), n)])
            self.assertEqual({(g["fixed_s"], g["missing"]) for g in r["gaps"]}, expected)
            self.assertEqual("CAMPAIGN_BLOCKED" in codes(r), not paths)
            self.assertEqual("CAMPAIGN_SHORT" in codes(r), any(t < p["min_s"] for t in fixed))
            self.assertEqual("CAMPAIGN_LONG" in codes(r), any(t+n > p["max_s"] for t, n in paths.values()))

    def test_prune_irrelevant_grants_and_bound_live_states(self):
        choices = [[route(f"A{i}", 1, grants=[str(i)]), route(f"B{i}", 1)] for i in range(40)]
        r = campaign.audit(story(*choices))
        self.assertEqual(r["complete"], 2**40)
        choices = choices[:14] + [[route("fin", 1, needs=[str(i) for i in range(14)])]]
        with self.assertRaises(ValueError):
            campaign.audit(story(*choices))

    def test_invalid_contracts(self):
        base = story([route("A", 11)])
        for p in (story(), story([]), story([route("A", 0)]), story([route("A", 1.5)]),
                  story([route("A", True)]), story([route("A", 10, needs=["a"], grants=["a"])]),
                  story([route("A", 2, grants=["a"]), route("B", 10, needs=["a"])]),
                  story([route("A", 5)], [route("A", 6)]), story([route("A", 5, grants=["a", "a"])]),
                  dict(base, initial=["a", "a"]), dict(base, side=[route("A", 4)]), dict(base, min_s=21),
                  dict(base, chapters=base["chapters"]*2), dict(base, side=[route("B", 0)]),
                  dict(base, add_s=3), story([route(str(i), 1) for i in range(33)])):
            with self.subTest(p=p), self.assertRaises(ValueError):
                campaign.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "campagne.json"
            cmd = [sys.executable, str(SKILL / "scripts" / "campaign.py"), str(path), "--json"]
            for minimum, code in ((2100, 0), (2190, 1), (-1, 2)):
                p = dict(example(), min_s=minimum)
                path.write_text(json.dumps(p), encoding="utf-8-sig")
                result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, code, result.stderr)
                if code == 2:
                    self.assertIn("invalide", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                else:
                    self.assertEqual(json.loads(result.stdout), campaign.audit(p))
