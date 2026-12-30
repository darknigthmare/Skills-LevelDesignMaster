import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL/"scripts"))
import blockout
import export_blockout
import geometry
import review
import review_html


def spec():
    return json.loads((SKILL/"assets/blockout.json").read_text(encoding="utf-8"))


def tiny():
    d = spec()
    d.update(rooms={k:d["rooms"][k] for k in ("digue","cabine")}, exit="cabine", links=d["links"][:1],
             styles={}, squads={}, goals={}, required=[], targets=dict(step_ms=500, rush_step_ms=250,
             min_ms=0, rush_min_ms=0))
    for room in d["rooms"].values():
        room.pop("style")
    return d


class Blockout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = blockout.audit(spec())

    def test_example(self):
        r = self.r
        self.assertFalse(r["issues"])
        self.assertTrue(r["complete"])
        self.assertEqual([len(r[k]) for k in ("sections","props","enemies")],[14,66,6])
        self.assertEqual(r["fastest"]["time_ms"],116000)
        self.assertEqual(r["rush"]["time_ms"],68300)
        self.assertEqual(r["stealth"]["steps"],214)
        self.assertEqual(r["fastest"]["exposed_steps"],14)
        self.assertEqual(r["stealth"]["exposed_steps"],0)
        self.assertEqual(r["alternatives"][0]["route"]["steps"],232)
        self.assertNotIn(r["alternatives"][0]["at"], r["alternatives"][0]["route"]["path"])
        self.assertIn(r["alternatives"][0]["at"], r["fastest"]["path"])
        self.assertFalse(r["bypass"])

    def test_replay_all_paths(self):
        r = self.r
        danger = {tuple(cell) for e in r["enemies"] for cell in [e["at"],*e["visible"]]}
        for p in [r["fastest"], r["rush"], r["stealth"],r["alternatives"][0]["route"]]:
            got = set()
            self.assertEqual(p["path"][0], r["start"])
            self.assertEqual(p["path"][-1],r["exit"])
            for i,(x,y) in enumerate(p["path"]):
                if i:
                    a,b = p["path"][i-1]
                    self.assertEqual(abs(x-a)+abs(y-b),1)
                self.assertNotIn(r["grid"][y][x],"#F")
                if p == r["stealth"]:
                    self.assertNotIn((x,y),danger)
                for l in r["locks"]:
                    if l["at"] == [x,y]:
                        self.assertTrue(got.issuperset(l["needs"]))
                for k in p["actions"]:
                    if k["step"] == i:
                        self.assertEqual(r["keys"][k["id"]]["at"],[x,y])
                        got.add(k["id"])
            self.assertEqual(got,set(r["required"]))

    def test_geometry_and_access(self):
        r = self.r
        by_id = {p["id"]:p for p in r["props"]}
        self.assertEqual(len(by_id),len(r["props"]))
        for p in r["props"]:
            if p["on"]:
                self.assertEqual(by_id[p["on"]]["group"], p["group"])
            for x,y in p["cells"]:
                self.assertEqual(r["grid"][y][x],"F")
        uses = [g["use"] for g in r["groups"]]
        for e in r["enemies"]:
            self.assertNotIn(e["at"], uses)
            steps = r["sections"][e["room"]]["route"]
            self.assertEqual(e["visible_steps"], [i for i,v in enumerate(steps) if v in e["visible"]])
        for x,y in uses:
            self.assertIn(r["grid"][y][x],"=D")
        obj = geometry.build(r)
        self.assertEqual(len(obj["props"]),66)
        self.assertEqual(len(obj["markers"]),11)
        self.assertEqual(len(obj["locks"]),4)

    def test_bypass(self):
        d = spec()
        d["links"][-2].pop("needs")
        r = blockout.audit(d)
        self.assertIn("BYPASS",{i["code"] for i in r["issues"]})
        self.assertEqual(r["bypass"]["missing"],["Vanne"])

    def test_branch_lost(self):
        d = tiny()
        d["links"][0]["alternative"] = True
        self.assertEqual(blockout.audit(d)["issues"][0]["code"],"ALT_BLOCKED")

    def test_duration_deficit(self):
        d = tiny()
        d["targets"].update(min_ms=12000,rush_min_ms=8000,min_steps=25)
        r = blockout.audit(d)
        self.assertEqual({i["code"] for i in r["issues"]},{"ROUTE_SHORT","RUSH_ROUTE_SHORT","LAYOUT_SMALL"})
        self.assertEqual(r["missing_steps"],19)

    def test_disconnected(self):
        d = tiny()
        d["goals"]["roue"] = dict(room="cabine", at=[1,6], use_ms=300)
        d["required"] = ["roue"]
        d["links"][0]["needs"] = ["roue"]
        r = blockout.audit(d)
        self.assertIn("UNREACHED_ROOM",{i["code"] for i in r["issues"]})
        self.assertIsNone(r["fastest"])

    def test_no_stealth(self):
        d = spec()
        roles = d["squads"]["port"]["roles"]
        roles["guetteur"].update(fov_deg=90,range=5)
        roles["garde"]["fov_deg"]=80
        d["seed"]=43
        self.assertIn("NO_STEALTH",str(blockout.audit(d)["issues"]))

    def test_bad_placement(self):
        d = spec()
        d["squads"]["port"]["budget"]=4
        r = blockout.audit(d)
        self.assertEqual(sum(i["code"]=="NO_DEFENSE" for i in r["issues"]),3)

    def test_invalid(self):
        for change in (dict(size=[16,13]), dict(cell_m=False), dict(seed=-5), dict(exit="digue"),
                       dict(links=[]),dict(links=tiny()["links"]*2),dict(rooms=[]),dict(required=["x"]),
                       dict(goals={"x":dict(room="digue",at=[8,6],use_ms=0)})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                blockout.audit(dict(tiny(),**change))

    def test_unchanged_replay(self):
        self.assertEqual(self.r,blockout.audit(spec()))

    def test_export(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)/"lot"
            d = tiny()
            d["targets"]["min_steps"]=5000
            self.assertTrue(export_blockout.export(d,root)["issues"])
            self.assertFalse(root.exists())
            d = tiny()
            d["rooms"]["cabine"]["purpose"] = "</script><script>wrong()</script>"
            r = export_blockout.export(d,root)
            self.assertEqual(len(list(root.iterdir())),5)
            html = (root/"play.html").read_text(encoding="utf-8")
            self.assertNotIn("><script>wrong",html)
            self.assertNotIn("__LAYOUT_DATA__", html)
            self.assertEqual(json.loads((root/"layout.json").read_text(encoding="utf-8")),r)
            ET.parse(root/"map.svg")
            with self.assertRaises(FileExistsError):
                export_blockout.export(d,root)

    def test_review(self):
        r = review.review(SKILL/"assets/review-layout.json")
        self.assertEqual(r["issues_count"],0)
        self.assertIn("66 objets",review.render(r))
        html = review_html.page(r,review.LABELS,review.ROUTES,review.describe)
        for value in ("Postes de défense","À couvert","Détours des objectifs","<svg","232","206"):
            self.assertIn(value,html)
        self.assertEqual(len(r["cases"]),5)
