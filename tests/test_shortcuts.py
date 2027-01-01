"""Vérifier les témoins de raccourcis et les bornes, sans dépendance au moteur."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL/"scripts"))
import shortcuts


def fixture(name="shortcuts"):
    return json.loads((SKILL/"assets"/(name+".json")).read_text(encoding="utf-8"))


def edge(a, b, cost, **kwargs):
    return {"from": a, "to": b, "mode": "pied", "time_ms": cost, **kwargs}


def small():
    return dict(name="Test", nodes=["a","b","c"], modes=["pied"], start=dict(node="a",mode="pied"),
                exit="c", min_ms=0, max_saved_pct=100, announced=["ab","bc"],
                actions=dict(ab=edge("a","b",300),bc=edge("b","c",100)))


def codes(r):
    return {i["code"] for i in r["issues"]}


class Shortcuts(unittest.TestCase):
    def test_two_clocks(self):
        spec = fixture()
        frozen = deepcopy(spec)
        r = shortcuts.audit(spec)
        self.assertEqual(spec, frozen)
        self.assertEqual(r["status"],"within_model")
        self.assertTrue(r["complete"])
        self.assertEqual(r["announced"]["time_ms"],415000)
        self.assertEqual(r["fastest"],r["compliant"])
        self.assertEqual(r["fastest"]["time_ms"],249000)
        self.assertEqual(r["fastest"]["elapsed_ms"],369000)
        self.assertEqual(r["quickest"]["elapsed_ms"],285000)
        self.assertIn("lac",r["quickest"]["actions"])
        self.assertNotIn("dynamo",r["quickest"]["actions"])
        self.assertEqual(r["saved_ms"],166000)
        self.assertEqual(r["saved_pct"],40)
        self.assertEqual(r["skipped"],["dunes","col"])
        self.assertIn("encorder",r["added"])
        self.assertIn("285 s",shortcuts.render(r))
        self.assertEqual(r,json.loads(json.dumps(r,allow_nan=False)))
        spec["actions"] = dict(reversed(list(spec["actions"].items())))
        self.assertEqual(shortcuts.audit(spec),r)

    def test_replay_witnesses(self):
        for name in ("shortcuts","shortcuts-failure"):
            spec = fixture(name)
            r = shortcuts.audit(spec)
            for route in ("announced","fastest","compliant","bypass","quickest"):
                witness = r[route]
                if not witness:
                    continue
                start = spec["start"]
                mode, node, charge = start["mode"], start["node"], start["charge"]
                owned, play, wait = set(), 0, 0
                self.assertEqual(len(witness["actions"]),len(witness["steps"]))
                self.assertEqual(len(witness["path"]),len(witness["actions"])+1)
                for i,key in enumerate(witness["actions"]):
                    step, a = witness["steps"][i], spec["actions"][key]
                    self.assertEqual(step["action"],key)
                    self.assertEqual(witness["path"][i],node)
                    self.assertEqual((a["from"],a["mode"]),(node,mode))
                    self.assertTrue(owned.issuperset(a.get("needs",[])))
                    self.assertEqual(set(step["acquired"]),set(a.get("grants",[]))-owned)
                    owned.update(a.get("grants",[]))
                    charge = min(spec["capacity"],charge+a.get("refill",0)-a.get("spend",0))
                    self.assertGreaterEqual(charge,0)
                    play += a["time_ms"]
                    wait += a.get("wait_ms",0)
                    mode, node = a.get("switch",mode), a["to"]
                    self.assertEqual((node,mode,charge),(step["node"],step["mode"],step["charge"]))
                    self.assertEqual((play,play+wait),(step["at_ms"],step["elapsed_ms"]))
                self.assertEqual(node,spec["exit"])
                self.assertEqual((play,wait),(witness["time_ms"],witness["wait_ms"]))
                self.assertEqual(set(witness["missing"]),set(spec["required"])-owned)

    def test_single_interventions(self):
        r = shortcuts.audit(fixture())
        self.assertEqual({k:p["extra_ms"] for k,p in r["probes"].items()},
                         {"dynamo":5000,"equiper":37000,"survol":5000})
        for key,p in r["probes"].items():
            self.assertNotIn(key,p["actions"])
        spec = dict(small(),probes=["bc"])
        probe = shortcuts.audit(spec)["probes"]["bc"]
        self.assertTrue(probe["complete"])
        self.assertIsNone(probe["fastest_ms"])
        self.assertIsNone(probe["extra_ms"])

    def test_bad_finish_and_fix(self):
        spec = fixture("shortcuts-failure")
        r = shortcuts.audit(spec)
        self.assertEqual(codes(r),{"SHORTCUT_BYPASS","SHORTCUT_DROP","SHORTCUT_SHORT"})
        self.assertEqual(r["bypass"]["missing"],["signal"])
        self.assertEqual(r["fastest"]["actions"],["bottes","bond"])
        self.assertEqual(r["compliant"]["time_ms"],150000)
        self.assertEqual(r["probes"]["bond"]["extra_ms"],141000)
        spec["actions"]["bond"]["needs"].append("signal")
        self.assertFalse(shortcuts.audit(spec)["issues"])

    def test_slower_bypass_is_still_a_bypass(self):
        spec = fixture()
        spec["actions"]["fuite"] = edge("garage","vigie",800000)
        r = shortcuts.audit(spec)
        self.assertEqual(codes(r),{"SHORTCUT_BYPASS"})
        self.assertEqual(r["fastest"],r["compliant"])
        self.assertEqual(r["bypass"]["actions"],["fuite"])

    def test_last_charge_is_worth_a_detour(self):
        spec = dict(small(),capacity=1)
        spec["start"]["charge"] = 1
        spec["actions"].update(dash1=edge("a","b",50,spend=1),
                               dash2=edge("b","c",10,spend=1))
        spec["actions"]["bc"]["time_ms"] = 600
        r = shortcuts.audit(spec)
        self.assertEqual(r["fastest"]["actions"],["ab","dash2"])
        self.assertEqual(r["fastest"]["time_ms"],310)
        spec["announced"] = ["dash1","dash2"]
        r = shortcuts.audit(spec)
        self.assertEqual(codes(r),{"SHORTCUT_PLAN"})
        self.assertIsNone(r["announced"])
        self.assertIsNone(r["saved_pct"])
        self.assertIn("charge",r["issues"][0]["detail"])

    def test_multiple_refills_and_zero_cycles(self):
        spec = dict(small(),capacity=2)
        spec["actions"].update(pile=edge("a","a",0,refill=1),
                               loop=edge("a","a",0), saut=edge("a","c",1,spend=2))
        r = shortcuts.audit(spec)
        self.assertTrue(r["complete"])
        self.assertEqual(r["fastest"]["actions"],["pile","pile","saut"])
        self.assertEqual([s["charge"] for s in r["fastest"]["steps"]],[1,2,0])

    def test_inherited_unlock_and_invalid_plan(self):
        spec = dict(small(),flags=["porte"])
        spec["actions"]["ab"]["needs"] = ["porte"]
        r = shortcuts.audit(spec)
        self.assertEqual(codes(r),{"SHORTCUT_PLAN","SHORTCUT_BLOCKED"})
        self.assertIsNone(r["fastest"])
        spec["start"]["has"] = ["porte"]
        self.assertFalse(shortcuts.audit(spec)["issues"])
        spec["announced"] = ["bc"]
        self.assertEqual(codes(shortcuts.audit(spec)),{"SHORTCUT_PLAN"})

    def test_no_valid_finish(self):
        spec = dict(small(),flags=["sceau"],required=["sceau"])
        r = shortcuts.audit(spec)
        self.assertEqual(codes(r),{"SHORTCUT_PLAN","SHORTCUT_BLOCKED","SHORTCUT_BYPASS"})
        self.assertIsNone(r["compliant"])
        self.assertIsNone(r["quickest"])
        self.assertIsNotNone(r["bypass"])

    def test_ties_and_zero_baseline(self):
        spec = small()
        for a in spec["actions"].values():
            a.update(time_ms=0,wait_ms=10)
        spec["actions"]["direct"] = edge("a","c",0,wait_ms=1)
        r = shortcuts.audit(spec)
        self.assertEqual(r["fastest"]["actions"],["direct"])
        self.assertIsNone(r["saved_pct"])
        self.assertEqual(r["saved_ms"],0)
        self.assertFalse(r["issues"])

    def test_limit_is_not_a_proof_of_failure(self):
        for cap in (1,50000):
            with self.subTest(cap=cap),patch.object(shortcuts,"MAX_WORK",1):
                r = shortcuts.audit(dict(small(),max_states=cap))
                self.assertFalse(r["complete"])
                self.assertEqual(codes(r),{"SHORTCUT_LIMIT"})
                self.assertIsNone(r["fastest"])
                self.assertLessEqual(r["states"],cap)
                self.assertLessEqual(r["transitions"],1)

    def test_invalid_inputs(self):
        for update in (dict(nodes=["a","a","c"]),dict(announced=[]),dict(announced=["?"]),
                       dict(min_ms=True),dict(max_saved_pct=101),dict(probes=["ab","ab"]),
                       dict(required=["?"],flags=[]),dict(capacity=65),dict(max_states=0),
                       dict(start=dict(mode="pied",node="a",charge=1)),dict(actions=[])):
            with self.subTest(update=update),self.assertRaises(ValueError):
                shortcuts.audit(dict(small(),**update))
        for change in (dict(time_ms=1.5),dict(wait_ms=-1),dict(switch="avion"),
                       dict(spend=0),dict(spend=2),dict(spend=1,refill=1),dict(grants=[{}]),
                       dict(needs=["?"]),dict(cost=42),{"from":"c"},dict(to="ailleurs")):
            spec = dict(small(),capacity=1)
            spec["actions"]["ab"].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                shortcuts.audit(spec)
