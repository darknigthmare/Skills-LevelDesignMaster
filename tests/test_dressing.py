from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import dressing


def plan():
    return json.loads((SKILL / "assets/dressing.json").read_text(encoding="utf-8"))


def codes(spec):
    return {i["code"] for i in dressing.audit(spec)["issues"]}


class Dressing(unittest.TestCase):
    def test_pumps(self):
        spec = plan()
        saved = deepcopy(spec)
        r = dressing.audit(spec)
        self.assertEqual(saved, spec)
        self.assertTrue(r["complete"] and r["feasible"])
        self.assertEqual((r["area_m2"], r["used_cells"], r["floor_limit"]), (132, 14, 29))
        self.assertEqual(r["counts"], dict(archives=1, atelier=2, casiers=2, crue=2, feu=0, pupitre=1))
        self.assertEqual(len(r["placements"]), 22)
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["needs"]["atelier"]["factor_pct"], 60)
        self.assertIn("8 postes", dressing.render(r))
        self.assertEqual(r, dressing.audit(dict(spec, sets=dict(reversed(list(spec["sets"].items()))))))

    def test_inactive(self):
        r = dressing.audit(dict(plan(), activity_pct=0, abandoned_pct=0))
        self.assertEqual((r["counts"]["atelier"], r["counts"]["archives"]), (0,0))
        self.assertEqual((r["counts"]["casiers"], r["counts"]["crue"]), (2,2))
        self.assertNotIn("atelier", r["posts"])

    def test_abandoned(self):
        r = dressing.audit(dict(plan(), abandoned_pct=100, history=["incendie"]))
        self.assertEqual((r["counts"]["atelier"], r["counts"]["pupitre"]), (0,0))
        self.assertEqual((r["counts"]["archives"], r["counts"]["feu"], r["counts"]["crue"]), (3,2,0))
        self.assertTrue(all(x["kind"]!="dépôt de vase" for x in r["placements"]))

    def test_service_capacity(self):
        d = plan()
        d["peak"]["pilotage"] = 4
        r = dressing.audit(d)
        self.assertIn("SERVICE_CAP", codes(d))
        self.assertEqual(r["needs"]["pupitre"]["requested"], 2)
        self.assertEqual(r["counts"]["pupitre"], 1)

    def test_tight_budget(self):
        r = dressing.audit(dict(plan(), max_floor_pct=10))
        self.assertEqual({i["code"] for i in r["issues"]},{"DRESS_SHORT"})
        self.assertEqual((r["counts"]["atelier"], r["counts"]["crue"]), (2,1))
        self.assertEqual(r["used_cells"],13)
        self.assertEqual(r["floor_limit"],13)
        r = dressing.audit(dict(plan(), max_floor_pct=3))
        self.assertEqual(r["issues"][0]["code"], "DRESS_FLOOR")
        self.assertEqual(r["placements"], [])
        self.assertFalse(r["feasible"])

    def test_capacity_from_area(self):
        d = plan()
        d["peak"]["distribution"] = 0
        self.assertEqual(dressing.audit(dict(d, cell_m=.5))["counts"]["casiers"], 1)
        self.assertEqual(dressing.audit(d)["counts"]["casiers"], 2)
        self.assertEqual(dressing.audit(dict(d, cell_m=2))["counts"]["casiers"], 3)
        d["sets"]["casiers"].update(m2_per_set=1.32)
        self.assertEqual(dressing.audit(dict(d, cell_m=.1))["needs"]["casiers"]["area"], 1)

    def test_unreachable_pocket(self):
        d = dict(plan(), grid=["##########", "D....#...#", "#....#...#", "##########"],
                 max_floor_pct=100)
        d["sets"] = {"pupitre":d["sets"]["pupitre"]}
        self.assertEqual(dressing.audit(d)["area_m2"],9)

    def test_supports_and_posts_available(self):
        snapshots = set()
        for seed in range(10):
            r = dressing.audit(dict(plan(),seed=seed))
            self.assertFalse(r["issues"])
            snapshots.add(tuple(r["grid"]))
            accessible = dressing.reachable([line.replace("F","#") for line in r["grid"]])
            self.assertTrue(all(tuple(c) in accessible for v in r["posts"].values() for c in v))
            by_id = {p["id"]:p for p in r["placements"]}
            for p in by_id.values():
                if p["on"]:
                    base = by_id[p["on"]]
                    self.assertEqual(base["group"],p["group"])
                    self.assertTrue(all(c in base["cells"] for c in p["cells"]))
                else:
                    self.assertTrue(all(r["grid"][y][x]=="F" for x,y in p["cells"]))
        self.assertGreater(len(snapshots),1)

    def test_exhaustion(self):
        r = dressing.audit(dict(plan(), max_states=1))
        self.assertFalse(r["complete"])
        self.assertIsNone(r["feasible"])
        self.assertEqual(r["issues"][0]["code"],"SEARCH_LIMIT")
        self.assertEqual(r["posts"],{})

    def test_invalid(self):
        for changes in (dict(peak={}),dict(history=["crue","crue"]),dict(abandoned_pct=101),
                        dict(cell_m=0),dict(activity_pct=True),dict(grid=["D..",".."]),dict(sets={})):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                dressing.audit(dict(plan(),**changes))
        for changes in (dict(priority=False),dict(use="inconnu"),dict(state="trace"),dict(people_per_set=0),
                        dict(minimum=4),dict(limit=0),dict(event="crue"),dict(props={})):
            d = plan()
            d["sets"]["pupitre"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                dressing.audit(d)

    def test_cli(self):
        result = subprocess.run([sys.executable,str(SKILL/"scripts/dressing.py"),
                                 str(SKILL/"assets/dressing.json"),"--json"], capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout), dressing.audit(plan()))
