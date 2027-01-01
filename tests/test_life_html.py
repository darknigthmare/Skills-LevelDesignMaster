import json
from pathlib import Path
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import dressing
import life_html
import routines


def load(name):
    return json.loads((SKILL / ("assets/"+name+".json")).read_text(encoding="utf-8"))


def read_data(html):
    return json.loads(html.split('<script id="data" type="application/json">')[1].split('</script>')[0])


class LifeView(unittest.TestCase):
    def setUp(self):
        self.decor = dressing.audit(load("dressing"))
        self.plan = load("routines")

    def test_roundtrip(self):
        report = routines.audit(self.plan,self.decor)
        html = life_html.page(self.decor,report)
        self.assertEqual(read_data(html),[self.decor,report])
        for node in ('id="slider"','id="board"','id="issues"','id="sets"','id="play"',
                     'aria-labelledby="mapTitle mapDesc"', 'role="status"'):
            self.assertIn(node,html)
        self.assertNotIn("__LIFE_DATA__",html)

    def test_text_safety(self):
        bad = '</script><img src=x onerror=alert(1)> & "É"'
        self.plan["actors"]["Aya"]["role"] = bad
        self.plan["name"] = bad
        self.decor["placements"][0]["kind"] = bad
        report = routines.audit(self.plan)
        html = life_html.page(self.decor,report)
        self.assertNotIn("<img",html)
        self.assertNotIn("innerHTML",html)
        self.assertEqual(html.count("</script>"),2)
        self.assertEqual(read_data(html)[1]["name"],bad)

    def test_mismatch_and_unsolved(self):
        report = routines.audit(self.plan)
        with self.assertRaises(ValueError):
            life_html.page(dict(self.decor,posts={}),report)
        with self.assertRaises(ValueError):
            life_html.page(dict(self.decor,feasible=None),report)
        with self.assertRaises(ValueError):
            life_html.page(self.decor,dict(report,frames=[]))

    def test_partial_and_disruption(self):
        self.plan["max_states"] = 1
        report = routines.audit(self.plan)
        self.assertEqual(len(report["frames"]),1)
        self.assertIn("ROUTINE_LIMIT",life_html.page(self.decor,report))
        self.plan.pop("max_states")
        self.plan["incident"]["closed"].append([8,3])
        report = routines.audit(self.plan)
        self.assertIn("RESPONSE_LATE",life_html.page(self.decor,report))
