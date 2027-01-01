import copy
from collections import deque
import itertools
import json
from math import dist
from pathlib import Path
import random
import subprocess
import sys
import unittest


SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0,str(SKILL / "scripts"))
import storeys


def fixture():
    return json.loads((SKILL / "assets/storeys.json").read_text(encoding="utf-8"))


def errors(r):
    return {i["code"] for i in r["issues"]}


class Storeys(unittest.TestCase):
    def setUp(self):
        self.p = fixture()

    def test_station(self):
        original = copy.deepcopy(self.p)
        r = storeys.audit(self.p)
        self.assertFalse(r["issues"])
        self.assertEqual(self.p,original)
        self.assertEqual(len(r["levels"]),3)
        self.assertEqual(len(r["rooms"]),6)
        self.assertEqual(len(r["scales"]),9)
        normal = r["routes"]["inspection"]["normal"]
        self.assertEqual(normal["links"],["service","cabine"])
        self.assertAlmostEqual(normal["distance_m"],60)
        self.assertAlmostEqual(normal["time_s"],52/1.4+8/2.5+1.6)
        self.assertEqual(r["routes"]["inspection"]["outage"]["links"],["secours","passerelle"])
        self.assertEqual(r["routes"]["chariot"]["normal"]["links"],["livraison","manutention"])
        self.assertIsNone(r["routes"]["chariot"]["outage"])
        self.assertIn("panne",storeys.render(r))

    def test_route_lengths_and_surfaces(self):
        r = storeys.audit(self.p)
        for profile in r["routes"].values():
            for case in ("normal","outage"):
                journey = profile[case]
                if not journey:
                    continue
                points = journey["path"]
                self.assertAlmostEqual(sum(dist(a,b) for a,b in zip(points,points[1:])), journey["distance_m"])
                self.assertAlmostEqual(journey["wait_s"]+journey["move_s"],journey["time_s"])
                self.assertEqual(len(journey["rooms"]),len(journey["links"])+1)
                if case=="outage":
                    self.assertTrue(all(r["links"][k]["kind"]!="lift" for k in journey["links"]))
        self.assertEqual(r["routes"]["inspection"]["normal"]["path"][0],[7,-4,6])
        self.assertEqual(r["routes"]["inspection"]["normal"]["path"][-1],[53,4,6])

    def test_reverse_connections(self):
        base = storeys.audit(self.p)
        for link in self.p["links"].values():
            link["a"],link["b"]=link["b"],link["a"]
        r = storeys.audit(self.p)
        self.assertEqual(r["routes"],base["routes"])
        self.assertFalse(r["issues"])
        self.p["profiles"]["inspection"].update(start="tour",exit="pompes")
        other = storeys.audit(self.p)["routes"]["inspection"]
        self.assertEqual(other["outage"]["links"],["passerelle","secours"])
        self.assertAlmostEqual(other["outage"]["distance_m"],base["routes"]["inspection"]["outage"]["distance_m"])

    def test_vehicle_cannot_exit_too_small_cabin(self):
        self.p["profiles"]["chariot"].update(size_m=[2.1,2.5,7.55],turn_m=8)
        r = storeys.audit(self.p)
        self.assertIn("cabin",r["routes"]["chariot"]["rejected"]["livraison"])
        self.assertIn("NO_ROUTE",errors(r))
        self.assertIn("SCALE_DRIFT",errors(r))

    def test_height_width_clearance(self):
        self.p["links"]["manutention"].update(width_m=2.39,height_m=2.64)
        r = storeys.audit(self.p)
        self.assertIn("NO_ROUTE",errors(r))
        self.assertEqual(r["routes"]["chariot"]["rejected"]["manutention"],["width","height"])
        self.p["links"]["manutention"].update(width_m=2.40,height_m=2.65)
        self.assertFalse(storeys.audit(self.p)["issues"])

    def test_headroom_during_first_steps(self):
        self.p["links"]["secours"]["height_m"] = 2.1
        r = storeys.audit(self.p)
        self.assertIn("headroom",r["routes"]["inspection"]["rejected"]["secours"])
        self.assertIn("LIFT_OUTAGE",errors(r))

    def test_grade_and_lift_dependency(self):
        self.p["links"]["secours"]["steps"] = 10
        self.p["links"]["passerelle"]["steps"] = 48
        self.p["profiles"]["chariot"]["require_outage"] = True
        r = storeys.audit(self.p)
        skipped = r["routes"]["inspection"]["rejected"]
        self.assertIn("step",skipped["secours"])
        self.assertIn("tread",skipped["passerelle"])
        self.assertEqual(sum(i["code"]=="LIFT_OUTAGE" for i in r["issues"]),2)

    def test_secret_and_wait(self):
        self.p["profiles"]["maintenance"]["secret"] = False
        self.p["links"]["service"]["wait_s"] = 80
        r = storeys.audit(self.p)
        self.assertIn("secret",r["routes"]["maintenance"]["rejected"]["coursive"])
        self.assertIn("inspection",r["routes"]["maintenance"]["normal"]["links"])
        self.assertNotIn("service",r["routes"]["inspection"]["normal"]["links"])

    def test_collisions(self):
        self.p["props"]["grue"] = dict(room="pompes",at=[11,2],size_m=[1,4,2])
        self.p["rooms"]["niche"] = dict(level="cales",rect=[14,2,18,4])
        self.p["links"]["secours"]["via"] = 4
        self.p["links"]["inspection"]["height_m"] = 4
        r = storeys.audit(self.p)
        self.assertTrue({"PROP_OUTSIDE","PROP_OVERLAP","VOLUME_OVERLAP","PORT_OVERLAP","APERTURE_HEIGHT"} <= errors(r))
        self.assertIn(dict(kind="prop",id="grue"),r["unverified"])

    def test_scale_threshold(self):
        self.p["props"]["moteur"]["size_m"][0] = 2.04
        self.assertNotIn("SCALE_DRIFT",errors(storeys.audit(self.p)))
        self.p["props"]["moteur"]["size_m"][0] = 2.041
        self.assertIn("SCALE_DRIFT",errors(storeys.audit(self.p)))

    def test_blocked_center_and_door(self):
        self.p["props"]["moteur"]["at"] = [7,6]
        self.p["props"]["console"]["at"] = [47.25,3]
        r = storeys.audit(self.p)
        self.assertIn("NO_ROUTE", errors(r))
        self.assertIn("pompes",r["routes"]["inspection"]["blocked_rooms"])
        self.assertIn("approach/tour",r["routes"]["inspection"]["rejected"]["cabine"])

    def test_middle_of_room_cut_by_object(self):
        self.p["props"] = {"barriere":dict(room="hall",at=[34,6],size_m=[1,2,11.8])}
        r = storeys.audit(self.p)
        self.assertIn("hall",r["routes"]["inspection"]["blocked_rooms"])
        self.assertIn("NO_ROUTE",errors(r))

    def test_missing_and_invalid_records(self):
        for obj,key,value in [
            ("profiles/inspection","start","other"),
            ("profiles/inspection","exit","pompes"),
            ("profiles/inspection","secret",1),
            ("profiles/inspection","turn_m",.1),
            ("profiles/chariot","max_step_m",float("nan")),
            ("rooms/pompes","rect",[0,0,0,12]),
            ("rooms/pompes","level",[]),
            ("props/relais","reference_m",[False,1,1]),
            ("levels/surface","clear_m",float("inf")),
            ("links/secours","steps",0),
            ("links/cabine","speed_mps",0),
            ("links/collecteur","via",27),
            ("links/livraison","a","pompes"),
            ("links/inspection","kind","walk"),
            ("links/manutention","wait_s",4)]:
            p = fixture()
            parent,child = obj.split("/")
            p[parent][child][key] = value
            with self.subTest(field=key),self.assertRaises(ValueError):
                storeys.audit(p)

    def test_vertical_and_longitudinal_axes(self):
        for room in self.p["rooms"].values():
            x,z,a,b = room["rect"]
            room["rect"] = [z,x,b,a]
        for prop in self.p["props"].values():
            prop["at"].reverse()
            prop["size_m"].reverse()
            prop["reference_m"].reverse()
        r = storeys.audit(self.p)
        self.assertFalse(r["issues"])
        self.assertEqual(len([v for v in r["volumes"] if v["kind"]=="step"]),71)
        self.assertAlmostEqual(r["routes"]["inspection"]["normal"]["distance_m"],60)

    def test_obj(self):
        r = storeys.audit(self.p)
        boxes = r["volumes"]
        lines = storeys.obj(r).splitlines()
        for prefix,factor in [("o ",1),("v ",8),("f ",6)]:
            self.assertEqual(sum(l.startswith(prefix) for l in lines),len(boxes)*factor)
        self.assertEqual(len({v["id"] for v in boxes}),len(boxes))
        def bounds(v):
            return [(c-w/2,c+w/2) for c,w in zip(v["center"],v["size"])]
        for a,b in itertools.combinations(boxes,2):
            self.assertFalse(storeys.overlap(bounds(a),bounds(b)),(a["id"],b["id"]))
        top = [v for v in boxes if v["kind"]=="step" and v["owner"]=="passerelle"]
        self.assertEqual(len(top),24)
        self.assertAlmostEqual(max(v["center"][1]+v["size"][1]/2 for v in top),4)

    def test_cli(self):
        p = subprocess.run([sys.executable,str(SKILL/"scripts/storeys.py"),
                            str(SKILL/"assets/storeys.json"),"--json"],capture_output=True,check=True)
        self.assertEqual(json.loads(p.stdout)["unit"],"m")

    def test_orthogonal_oracle(self):
        # Les limites entières d’obstacles permettent un oracle de pas unitaires.
        rng = random.Random(147)
        for _ in range(75):
            solids = []
            for _rect in range(6):
                x,y = rng.randrange(0,8),rng.randrange(0,8)
                solids.append([(x,x+2),(y,y+2)])
            start,end = (0,0),(9,9)
            # Éviter les sommets initial ou final dans un obstacle.
            solids = [r for r in solids if not any(all(lo<x<hi for x,(lo,hi) in zip(v,r)) for v in (start,end))]
            graph = storeys.indoors([(0,9),(0,9)],solids,[start,end])
            best,_ = storeys.shortest(graph,start)
            lengths = {start:0}
            todo = deque([start])
            while todo:
                a,b = todo.popleft()
                for x,y in ((a+1,b),(a,b+1),(a-1,b),(a,b-1)):
                    if (x,y) in lengths or not (0<=x<=9 and 0<=y<=9):
                        continue
                    if any(lo<x<hi and y0<y<y1 for (lo,hi),(y0,y1) in solids):
                        continue
                    lengths[x,y] = lengths[a,b]+1
                    todo.append((x,y))
            self.assertEqual(best.get(end),lengths.get(end))
