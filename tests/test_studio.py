"""Vérifier ensemble les exports du port et les refus sur données contradictoires."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]/".agents"/"skills"/"level-design-master"
sys.path.insert(0,str(SKILL/"scripts"))
import agentsim
import blockout
import director
import expedition
import review
import review_html
import studio
import studio_html

ASSETS = SKILL/"assets"


class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = studio.assemble(ASSETS/"studio.json")
        cls.d = cls.report["reports"]["director"]

    def test_out_of_sample(self):
        self.assertEqual(self.report["issues"],[])
        self.assertEqual(len(self.d["trials"]),11)
        self.assertEqual(self.d["cost"],6)
        self.assertEqual(self.d["before"]["times_ms"],self.d["after"]["times_ms"])
        a,b = (self.d["validation"][k] for k in ("before","after"))
        self.assertEqual((len(a["runs"]),len(b["runs"])),(24,24))
        self.assertGreater(a["longest"],600)
        self.assertLessEqual(b["longest"],600)
        self.assertLess(b["median_ms"],a["median_ms"])
        self.assertEqual(b["success_pct"],100)

    def test_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"port"
            studio.export(self.report,root)
            self.assertTrue((root/"secteur"/"play.html").is_file())
            text = (root/"index.html").read_text(encoding="utf-8")
            self.assertNotIn("__STUDIO__",text)
            payload = json.loads(text.split('type="application/json">')[1].split('</script>')[0])
            self.assertEqual(set(payload["plans"]),{"life","crisis","play"})
            self.assertEqual(payload["plans"]["life"],(root/"personnel.html").read_text(encoding="utf-8"))
            self.assertEqual(review.read(root/"plan.json"),self.d["revised"])
            self.assertEqual(len(review.read(root/"passages.json")["passages"]),4)
            self.assertIn("v ",(root/"etages.obj").read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                studio.export(self.report,root)

    def test_no_partial_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"port"
            with patch.object(studio_html,"page",side_effect=ValueError("invalide")),self.assertRaises(ValueError):
                studio.export(self.report,root)
            self.assertFalse(root.exists())
            self.assertEqual(list(Path(tmp).iterdir()),[])
            with self.assertRaises(ValueError):
                studio.export(dict(self.report,issues=[1]),root)

    def test_html_safe(self):
        s = "</script><svg onload='example'>"
        html = studio_html.page(dict(self.report,name=s),blockout.audit(self.d["revised"]),{"play":s})
        self.assertNotIn(s,html)
        self.assertIn("\\u003c/script",html)
        self.assertNotIn(s,studio_html.details("agentsim",dict(self.d["after"]["bots"],runs=[
              dict(self.d["after"]["bots"]["runs"][0],id=s)])))

    def test_review(self):
        report = review.review(ASSETS/"review-estuary.json")
        self.assertEqual(report["issues_count"],0)
        self.assertEqual(len(report["cases"]),4)
        html = review_html.page(report,review.LABELS,review.ROUTES,review.describe)
        for label in ("Durée des missions","Étages et échelle","Décor fonctionnel","Crise et conséquences"):
            self.assertIn(label,html)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"plan.json").write_text(json.dumps(self.d["revised"]),encoding="utf-8")
            (root/"bots.json").write_bytes((ASSETS/"bot-settings.json").read_bytes())
            case = review.check_case(root,dict(id="Test",blockout="plan.json",agentsim="bots.json"),"project")
            self.assertFalse(case["issues"])
            self.assertEqual(case["results"]["agentsim"]["source"],"synthetic")

    def test_reject_tainted_seeds(self):
        rule = review.read(ASSETS/"director.json")["policy"]
        bots = review.read(ASSETS/"bot-settings.json")
        with self.assertRaisesRegex(ValueError,"inédites"):
            director.optimize(self.d["revised"],bots,dict(rule,validation_seeds=bots["seeds"]))

    def test_fail_closed(self):
        rule = review.read(ASSETS/"director.json")["policy"]
        cfg = review.read(ASSETS/"bot-settings.json")
        with patch.object(director,"validation",return_value=dict(issues=[dict(code="BOT_LOST")])):
            r = director.optimize(self.d["revised"],cfg,rule)
        self.assertIsNone(r["revised"])
        self.assertEqual(r["issues"][0]["code"],"VALIDATION_FAILED")

    def test_bad_trace(self):
        scene = blockout.audit(self.d["revised"])
        for route in [dict(path=[scene["start"],[1.1,2.0]],actions=[]),
                      dict(path=[scene["start"]],actions=[dict(id=[],step=0)]),
                      dict(scene["rush"],actions=[dict(scene["rush"]["actions"][0],at=[0,0])])]:
            with self.assertRaises(ValueError):
                agentsim.replay(scene,"Expert","direct",route,set(),1000)

    def test_timing(self):
        spec = review.read(ASSETS/"expedition.json")
        self.assertEqual(expedition.seconds(spec,dict(distance=0,active_s=1),True),1)
        stage = spec["stages"][0]
        stage["escape"]["action"] = "  "+stage["action"].upper()+" "
        with self.assertRaises(ValueError):
            expedition.validate(spec)


if __name__=="__main__":
    unittest.main()
