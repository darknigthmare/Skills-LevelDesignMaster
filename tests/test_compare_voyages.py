"""Comparabilité des parcours et maintien des objectifs de la révision de référence."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1]/".agents"/"skills"/"level-design-master"
sys.path.insert(0,str(SKILL/"scripts"))
import compare_voyages as diff
import review
import review_html
import voyage


def sample(m):
    items = []
    for fmt in m["formats"]:
        log = []
        for k in fmt["ids"]:
            track = m["water"][k]["main"]
            log.append(dict(id=k,variant="main",move_ms=round(track["length"]*1000/m["speed"]),
                            work_ms=1000,contacts=sum(1 for r in track["rows"] if r["kind"]=="goal"),
                            resets=0,impacts=0,other_ms=20,hints=0,turns=4,hull=4))
        items.append(dict(id=str(fmt["minutes"]),profile="discovery",source="author",minutes=fmt["minutes"],
                          outcome="completed",log=log))
    return dict(name=m["name"],version=m["version"],build=m["build"],attempts=items)


class Compare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = voyage.assemble(SKILL/"assets/voyage.json")["course"]
        cls.after = voyage.assemble(SKILL/"assets/traversee.json")["course"]

    def test_comparison(self):
        r = diff.compare(self.before,sample(self.before),self.after,sample(self.after))
        self.assertEqual(len(r["rows"]),4)
        self.assertTrue(r["prior_issues"])
        self.assertFalse(r["issues"])
        self.assertIn("90 minutes",diff.page(r))
        self.assertNotIn("<script>",diff.page(dict(r,name="</h1><script>")))
        self.assertEqual(r["players"],0)
        self.assertEqual(r["rows"][0]["current_m"],3635)

    def test_strict_scope(self):
        for key,val in (("fast",6),("version",self.before["version"]),("rules",9)):
            with self.assertRaises(ValueError):
                diff.compare(self.before,sample(self.before),dict(self.after,**{key:val}),sample(self.after))
        modified = deepcopy(self.after)
        modified["formats"][0]["min_fast_s"] = 1
        with self.assertRaisesRegex(ValueError,"Cibles"):
            diff.compare(self.before,sample(self.before),modified,sample(modified))
        new = sample(self.after)
        new["attempts"][0]["source"] = "new_player"
        with self.assertRaisesRegex(ValueError,"sources"):
            diff.compare(self.before,sample(self.before),self.after,new)

    def test_interruption_and_regression(self):
        new = sample(self.after)
        new["attempts"][0].update(outcome="abandoned",log=[])
        r = diff.compare(self.before,sample(self.before),self.after,new)
        self.assertTrue({"UNMATCHED","LOG_UNFINISHED"}<={i["code"] for i in r["issues"]})
        self.assertIn("—",diff.page(r))
        r = diff.compare(self.after,sample(self.after),self.before,sample(self.before))
        self.assertEqual(sum(i["code"]=="SHORTER" for i in r["issues"]),4)

    def test_gates_and_purposes(self):
        demo = review.review(SKILL/"assets/review-routes.json")
        self.assertFalse(demo["issues_count"])
        report = review_html.page(demo,review.LABELS,review.ROUTES,review.describe)
        for k in ("shortcuts","pressure","engagement"):
            self.assertIn(review.LABELS[k],report)
        case = review.check_case((SKILL/"assets").resolve(),dict(id="Test",shortcuts="shortcuts-failure.json"),"example")
        self.assertTrue(any(i["code"]=="SHORTCUT_BYPASS" for i in case["issues"]))

    def test_extensions_do_not_silently_change_contract(self):
        data = review.read(SKILL/"assets/voyage.json")
        mission = review.read(SKILL/"assets/expedition.json")
        ops = review.read(SKILL/"assets/traversee.json")["operations"]
        for change in (dict(meters=0),dict(mode="none"),dict(brief=""),dict(x=1)):
            with self.assertRaises(ValueError):
                voyage.compile_course(data,mission,dict(ops,bac=dict(ops["bac"],**change)))
        with self.assertRaises(ValueError):
            voyage.compile_course(data,mission,{})


if __name__=="__main__":
    unittest.main()
