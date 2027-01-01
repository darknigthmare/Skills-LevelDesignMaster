from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0,str(SKILL / "scripts"))
import pressure


def demo():
    return json.loads((SKILL / "assets" / "pressure.json").read_text(encoding="utf-8"))


def flat():
    targets = dict(notice_ms=500,max_interval_ms=500,max_step=5,opening_ms=500,
                   opening_distance=1,corridor=1,max_open_props=4,max_open_enemies=4,
                   max_visible_props=4,max_groups=1,max_pressure=5,min_rest_ms=250,
                   max_hot_ms=1000,flank_gap_deg=100,cover_range=3)
    samples = [dict(at_ms=i*250,at=[0,0],facing=[1,0]) for i in range(5)]
    return dict(name="Sas",unit="cases",dimensions=2,props={},enemies={},blocks={},
                samples=samples,camera=dict(fov_deg=90,range=5),targets=targets)


def enemy(x,y,group="nord",**changes):
    data = dict(at=[x,y],facing=[-x,-y],fov_deg=90,range=5,group=group,weight=1)
    data.update(changes)
    return data


def codes(spec):
    return {i["code"] for i in pressure.audit(spec)["issues"]}


class Pressure(unittest.TestCase):
    def test_estuaire(self):
        d = demo()
        original = deepcopy(d)
        r = pressure.audit(d)
        self.assertEqual(d,original)
        self.assertEqual(r,pressure.audit(original))
        self.assertEqual(r["status"],"within_model")
        self.assertEqual((r["distance"],r["duration_ms"],len(r["frames"])), (36,18000,36))
        self.assertEqual([s["duration_ms"] for s in r["spans"]], [2500,4500,3500,4500,3000])
        self.assertEqual(sum(s["distance"] for s in r["spans"]),36)
        self.assertEqual(r["opening"]["props"]["items"],["plan"])
        self.assertEqual(r["peak"]["groups"], dict(value=1,items=["amont"],at_ms=1750))
        self.assertEqual(r["peak"]["pressure"]["value"],3)
        self.assertEqual(r["enemies"]["vigie"]["first_attack_ms"],2500)
        self.assertIn("9 s sous menace",pressure.render(r))
        json.dumps(r,allow_nan=False)

    def test_opening_separates_distance_from_early_discovery(self):
        d = flat()
        d["samples"][-1]["at"] = [5,0]
        d["props"] = dict(proche=dict(at=[1,1]),lointain=dict(at=[4.5,0]),
                          cache=dict(at=[0.5,-1]),hors=dict(at=[0,-1.01]))
        d["targets"]["max_open_props"] = 2
        r = pressure.audit(d)
        self.assertEqual(codes(d),{"OPEN_PROPS"})
        self.assertEqual(r["opening"]["props"]["near"],["proche","cache"])
        self.assertEqual(r["opening"]["props"]["early"],["proche","lointain"])
        self.assertEqual(r["opening"]["props"]["items"],["cache","lointain","proche"])
        self.assertEqual(r["props"]["cache"]["station"],0.5)
        self.assertEqual(r["props"]["cache"]["offset"],1)

    def test_a_second_glimpse_does_not_complete_the_first(self):
        d = flat()
        d["props"]["vanne"] = dict(at=[2,0],must_notice=True)
        for i in (1,3):
            d["samples"][i]["hidden"] = ["vanne"]
        obj = pressure.audit(d)["props"]["vanne"]
        self.assertEqual((obj["visible_ms"],obj["longest_ms"],obj["noticed_ms"]),(500,250,None))
        self.assertEqual(codes(d),{"MISSED_ITEM"})
        del d["samples"][3]["hidden"]
        self.assertEqual(pressure.audit(d)["props"]["vanne"]["noticed_ms"],1000)
        self.assertFalse(codes(d))

    def test_real_clock_and_camera_zoom(self):
        d = flat()
        d["props"]["vanne"] = dict(at=[2,2],read_range=3)
        for s,ms in zip(d["samples"],[0,50,450,700,1000]):
            s["at_ms"] = ms
        d["samples"][0]["fov_deg"] = 60
        d["samples"][3]["range"] = 2
        obj = pressure.audit(d)["props"]["vanne"]
        self.assertEqual((obj["first_seen_ms"],obj["noticed_ms"],obj["longest_ms"]),(50,550,650))
        d["props"]["vanne"]["read_range"] = 2.8
        self.assertEqual(pressure.audit(d)["props"]["vanne"]["visible_ms"],0)

    def test_group_not_individual_and_simultaneity(self):
        d = flat()
        d["enemies"] = dict(a=enemy(3,1),b=enemy(3,-1))
        self.assertFalse(codes(d))
        d["enemies"]["b"]["group"] = "sud"
        d["samples"][0]["hidden"] = ["b"]
        self.assertEqual(codes(d),{"GROUP_VIEW"})
        self.assertEqual(pressure.audit(d)["peak"]["groups"]["at_ms"],750)
        for i,s in enumerate(d["samples"]):
            s["hidden"] = ["b"] if i<2 else ["a"]
        r = pressure.audit(d)
        self.assertFalse(r["issues"])
        self.assertEqual([o["noticed_ms"] for o in r["enemies"].values()],[500,1000])
        self.assertEqual(r["peak"]["groups"]["value"],1)

    def test_perception_and_danger_can_disagree(self):
        d = flat()
        d["enemies"] = dict(face=enemy(3,0),dos=enemy(-3,0,weight=4))
        d["blocks"] = dict(vitre=dict(box=[[1,-1],[2,1]],channels=["fire"]))
        d["targets"].update(max_pressure=3,max_open_enemies=1)
        r = pressure.audit(d)
        self.assertEqual(codes(d),{"OPEN_ENEMIES","PRESSURE_PEAK"})
        self.assertEqual(r["peak"]["pressure"]["items"],["dos"])
        self.assertEqual(r["frames"][2]["enemies"],["face"])
        self.assertEqual(r["opening"]["enemies"]["early"],["face","dos"])
        d["blocks"]["vitre"]["channels"] = ["sight"]
        self.assertFalse(pressure.audit(d)["frames"][2]["visible"])
        self.assertEqual(pressure.audit(d)["peak"]["pressure"]["value"],5)

    def test_surrounded_requires_a_reachable_safe_cover(self):
        d = flat()
        d["enemies"] = dict(a=enemy(4,0),b=enemy(0,4),c=enemy(-4,0),e=enemy(0,-4))
        self.assertEqual(codes(d),{"CROSSFIRE"})
        self.assertEqual(pressure.audit(d)["frames"][0]["clear_arc_deg"],90)
        d["covers"] = {"abri":[2,2]}
        self.assertEqual(codes(d),{"CROSSFIRE"})
        d["blocks"] = dict(haut=dict(box=[[1,2.4],[2.5,2.6]]),
                           droite=dict(box=[[2.4,1],[2.6,2.5]]))
        self.assertFalse(codes(d))
        self.assertEqual(pressure.audit(d)["frames"][0]["covers"],["abri"])
        d["blocks"]["fosse"] = dict(box=[[0.5,0.5],[1,1]],channels=["move"])
        self.assertEqual(codes(d),{"CROSSFIRE"})
        del d["blocks"]["fosse"]
        d["targets"]["cover_range"] = 2
        self.assertEqual(codes(d),{"CROSSFIRE"})
        del d["enemies"]["c"]
        self.assertFalse(codes(d))

    def test_3d_only_projects_bearings(self):
        d = flat()
        d.update(dimensions=3,up_axis=2)
        for s in d["samples"]:
            s["at"].append(0)
            s["facing"].append(0)
        for x,y,z in [(4,0,1),(0,4,-1),(-4,0,1),(0,-4,-1)]:
            obj = enemy(x,y)
            obj["at"].append(z)
            obj["facing"].append(-z)
            d["enemies"][str((x,y))] = obj
        self.assertEqual(codes(d),{"CROSSFIRE"})
        d["enemies"]["(4, 0)"]["at"][2] = 4
        self.assertFalse(codes(d))
        self.assertEqual(pressure.audit(d)["peak"]["pressure"]["value"],3)

    def test_short_rest_between_bursts_but_not_at_edges(self):
        d = flat()
        d["enemies"] = dict(a=enemy(3,0))
        d["samples"][1]["protected_from"] = ["a"]
        d["targets"].update(min_rest_ms=251,max_hot_ms=499)
        self.assertEqual(codes(d),{"SHORT_REST","LONG_EXPOSURE"})
        d["targets"].update(min_rest_ms=250,max_hot_ms=500)
        self.assertFalse(codes(d))
        d["samples"][0]["protected_from"] = ["a"]
        d["targets"]["min_rest_ms"] = 600
        self.assertFalse(codes(d))

    def test_long_quiet_time_or_distance_and_scenery_only(self):
        d = flat()
        d["targets"].update(max_quiet_ms=999,max_quiet_distance=0)
        self.assertEqual(codes(d),{"LONG_QUIET"})
        d["targets"]["max_quiet_ms"] = 1000
        self.assertFalse(codes(d))
        d["samples"][1]["at"] = [1,0]
        self.assertEqual(codes(d),{"LONG_QUIET"})
        d["targets"]["max_quiet_distance"] = 2
        self.assertFalse(codes(d))
        self.assertEqual(pressure.audit(d)["distance"],2)

    def test_compact_layout_has_its_own_budget(self):
        d = demo()
        d["props"]["treuil"]["at"] = [3,1.6,-1]
        d["enemies"]["gardien"]["group"] = "renfort"
        d["targets"]["max_visible_props"] = 1
        self.assertEqual(codes(d),{"OPEN_PROPS","PROP_VIEW","GROUP_VIEW"})
        d["targets"].update(max_open_props=2,max_groups=2,max_visible_props=2)
        self.assertFalse(codes(d))

    def test_tunnel_and_undersampling(self):
        d = flat()
        d["samples"][-1]["at"] = [6,0]
        d["blocks"] = dict(mur=dict(box=[[5,-1],[5.5,1]]))
        self.assertEqual(codes(d),{"ROUTE_BLOCKED","SAMPLING"})
        d["samples"][-1]["at"] = [0,0]
        d["samples"][-1]["at_ms"] = 1251
        self.assertEqual(codes(d),{"SAMPLING"})

    def test_invalid_inputs(self):
        for where,change in (
            ((),dict(dimensions=3)), ((),dict(up_axis=0)), ((),dict(samples=[])),
            ((),dict(props={"a":dict(at=[0,1])},enemies={"a":enemy(1,0)})),
            ((),dict(blocks=dict(a=dict(box=[[0,1],[1,1]])))),
            ((),dict(enemies={"a":enemy(1,0,weight=0)})),
            ((),dict(enemies={"a":enemy(1,0,group="  ")})),
            ((),dict(covers={"a":[1,2,3]})), ((),dict(props={"a":dict(at=[0,0],must_notice=1)})),
            (("camera",),dict(range=float("inf"))), (("camera",),dict(fov_deg=361)),
            (("targets",),dict(notice_ms=0)), (("targets",),dict(max_groups=True)),
            (("targets",),dict(flank_gap_deg=181)), (("targets",),dict(opening_ms=1001)),
            (("samples",0),dict(at_ms=1)), (("samples",1),dict(at_ms=0)),
            (("samples",2),dict(facing=[0,0])), (("samples",0),dict(at=[0,float("nan")])),
            (("samples",2),dict(hidden=["inconnu"])), (("samples",1),dict(protected_from=["inconnu"])),
        ):
            d = target = flat()
            for k in where:
                target = target[k]
            target.update(change)
            with self.subTest(where=where,change=change), self.assertRaises(ValueError):
                pressure.audit(d)
        d = flat()
        d.update(props={str(i):dict(at=[1,1]) for i in range(2000)},samples=d["samples"]*400)
        with self.assertRaisesRegex(ValueError,"Découper"):
            pressure.audit(d)

    def test_cli_json(self):
        proc = subprocess.run([sys.executable,"scripts/pressure.py","assets/pressure.json","--json"],
                              cwd=SKILL,capture_output=True,encoding="utf-8")
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(json.loads(proc.stdout),pressure.audit(demo()))


if __name__ == "__main__":
    unittest.main()
