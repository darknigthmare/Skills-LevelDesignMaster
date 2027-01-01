from copy import deepcopy
import json
from pathlib import Path
from random import Random
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import dressing
import routines


def plan(name="routines"):
    return json.loads((SKILL / ("assets/"+name+".json")).read_text(encoding="utf-8"))


def simple():
    return dict(name="Couloir",tick_ms=400,ticks=6,grid=["....."],posts={},
                waypoints={"vanne":[[4,0]]},actors={"agent":dict(start=[0,0],role="vigie",
                    agenda=[dict(post="vanne",action="ouvrir",ticks=2)])})


def codes(d):
    return {i["code"] for i in routines.audit(d)["issues"]}


class Routines(unittest.TestCase):
    def assertContinuity(self, d, r):
        frames = r["frames"]
        self.assertEqual(len(frames),r["elapsed_ticks"]+1)
        for t,(a,b) in enumerate(zip(frames,frames[1:])):
            self.assertEqual(b["tick"],t+1)
            p0,p1 = a["positions"],b["positions"]
            self.assertEqual(len(p1),len(set(map(tuple,p1.values()))))
            for k,(x,y) in p0.items():
                u,v = p1[k]
                self.assertIn(d["grid"][v][u], ".=D")
                step = abs(x-u)+abs(y-v)
                self.assertEqual(step,int(b["modes"][k]=="move"))
                if step:
                    self.assertFalse(any(p0[j]==p1[k] and p1[j]==p0[k] for j in p1))

    def test_pumps(self):
        d = plan()
        saved = deepcopy(d)
        decor = dressing.audit(plan("dressing"))
        self.assertEqual(d, routines.bind(d,decor))
        r = routines.audit(d,decor)
        self.assertEqual(d,saved)
        self.assertTrue(r["complete"])
        self.assertFalse(r["issues"])
        self.assertEqual(len(r["frames"]), 97)
        self.assertEqual(r["peak"]["refuge"],4)
        self.assertEqual(r["actors"]["Noé"]["cycles"],1)
        self.assertEqual(r["actors"]["Yann"]["wait"],12)
        self.assertEqual(max(v["done_at"] for v in r["actors"].values()),86)
        self.assertEqual([e["tick"] for e in r["events"] if e["kind"]=="meet"],[24])
        self.assertEqual(r["meetings"],["Panne de pompe"])
        self.assertIn("48 s", routines.render(r))
        self.assertContinuity(d,r)
        for frame in r["frames"][51:]:
            self.assertTrue(all(c not in d["incident"]["closed"] for c in frame["positions"].values()))
        self.assertEqual(r,routines.audit(dict(d,actors=dict(reversed(list(d["actors"].items()))))))

    def test_decor_drift(self):
        d = plan()
        decor = dressing.audit(plan("dressing"))
        decor["posts"]["pupitre"] = [[2,2]]
        with self.assertRaisesRegex(ValueError,"différents"):
            routines.audit(d,decor)
        self.assertEqual(routines.bind(d,decor)["posts"]["pupitre"],[[2,2]])
        with self.assertRaises(ValueError):
            routines.bind(d,dressing.audit(dict(plan("dressing"),max_states=1)))

    def test_time_exact(self):
        d = simple()
        r = routines.audit(d)
        self.assertEqual(r["actors"]["agent"]["done_at"],6)
        self.assertEqual([f["modes"]["agent"] for f in r["frames"][1:]],["move"]*4+["work"]*2)
        self.assertEqual(codes(dict(d,ticks=5)),{"AGENDA_SHORT"})
        d["actors"]["agent"]["agenda"][0]["after"]=3
        self.assertEqual(routines.audit(dict(d,ticks=9))["actors"]["agent"]["done_at"],9)

    def test_route_unavailable(self):
        d = simple()
        d["grid"] = ["..F.."]
        self.assertEqual(codes(d),{"ROUTINE_BLOCKED","AGENDA_SHORT"})
        d = plan()
        d["incident"]["closed"].append([8,3])
        self.assertIn("RESPONSE_LATE",codes(d))
        self.assertIn("ROUTINE_BLOCKED",codes(d))

    def test_deadline(self):
        d = plan()
        d["incident"]["deadline"]=86
        self.assertEqual(codes(d),set())
        d["incident"]["deadline"]=85
        self.assertEqual(codes(d),{"RESPONSE_LATE"})

    def test_timing_and_reaction(self):
        d = plan()
        r = routines.audit(d)
        self.assertEqual(r["frames"][52]["modes"]["Yann"],"scheduled")
        self.assertEqual(r["frames"][51]["modes"]["Noé"],"move")
        self.assertEqual(r["actors"]["Lise"]["response_at"],51)
        self.assertEqual(r["actors"]["Yann"]["response_at"],52)
        d["incident"]["closed"].append([7,8])
        self.assertIn("DOOR_OCCUPIED",codes(d))

    def test_capacity(self):
        d = plan()
        d["waypoints"]["refuge"].pop()
        self.assertIn("RESPONSE_LATE",codes(d))
        self.assertLessEqual(routines.audit(d)["peak"]["refuge"],3)
        self.assertIn("QUEUE_LONG",codes(dict(plan(),max_conflict_ticks=0)))

    def test_meeting(self):
        d = simple()
        d["grid"] = ["....."]
        d["waypoints"]["vanne"] = [[1,0],[2,0]]
        d["actors"]["agent"]["agenda"][0].update(meet="signal")
        d["actors"]["B"] = deepcopy(d["actors"]["agent"])
        d["actors"]["B"]["start"] = [4,0]
        r = routines.audit(d)
        self.assertEqual([e["tick"] for e in r["events"] if e["kind"]=="meet"],[4])
        self.assertEqual(r["actors"]["agent"]["meet_wait"],1)
        d["waypoints"]["vanne"] = [[1,0],[3,0]]
        self.assertIn("MEET_MISSED",codes(d))
        d["waypoints"]["vanne"] = [[1,0]]
        self.assertIn("MEET_MISSED",codes(d))

    def test_loop(self):
        d = simple()
        d["actors"]["agent"]["loop"] = True
        self.assertEqual(codes(dict(d,ticks=5)),{"PATROL_SHORT"})
        self.assertEqual(routines.audit(dict(d,ticks=10))["actors"]["agent"]["cycles"],3)

    def test_exhaustion(self):
        r = routines.audit(dict(plan(),max_states=1))
        self.assertEqual(r["states"],1)
        self.assertFalse(r["complete"])
        self.assertEqual(r["elapsed_ticks"],0)
        self.assertEqual(len(r["frames"]),1)
        self.assertEqual([i["code"] for i in r["issues"]],["ROUTINE_LIMIT"])

    def test_random_conflicts(self):
        rng = Random(87)
        reserved = [[x,y] for x in range(6) for y in range(5)]
        for trial in range(40):
            d = dict(simple(), grid=["......"]*5, ticks=20, waypoints={}, actors={})
            points = rng.sample(reserved,12)
            for i in range(6):
                d["waypoints"][str(i)] = [points[6+i]]
                d["actors"][str(i)] = dict(start=points[i],role="agent",
                                            agenda=[dict(post=str(i),action="test",ticks=1)])
            with self.subTest(trial=trial):
                self.assertContinuity(d,routines.audit(d))

    def test_invalid(self):
        for changes in (dict(tick_ms=False),dict(grid=["F...."]),dict(grid=[]),
                        dict(waypoints={"vanne":[[4,0],[4,0]]}),dict(ticks=0),dict(actors=[]),
                        dict(posts={"autre":[[4,0]]}),dict(incident=None)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                routines.audit(dict(simple(),**changes))
        for changes in (dict(start=[0,5]),dict(loop=True),dict(agenda=[]),dict(response=None)):
            d = plan()
            d["actors"]["Yann"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                routines.audit(d)

    def test_cli(self):
        result = subprocess.run([sys.executable,str(SKILL/"scripts/routines.py"),
                                 str(SKILL/"assets/routines.json"),"--json"],capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout), routines.audit(plan()))
