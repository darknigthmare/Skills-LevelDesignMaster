"""Tests de composition des missions et de rejeu sur des maquettes de taille contrôlée."""
from copy import deepcopy
import json
from math import ceil
from pathlib import Path
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import agentsim
import blockout
import expedition
import sessions


def sample(name):
    return json.loads((SKILL / "assets" / (name+".json")).read_text(encoding="utf-8"))


def codes(report):
    return {i["code"] for i in report["issues"]}


def stage(key, distance, active, pressure=1, **options):
    return dict(id=key, zone="Bassin", kind=key, action="activer "+key, effect="ouvrir "+key,
                distance=distance, active_s=active, pressure=pressure, **options)


def mission():
    # 20 + 40 s en marche normale. En rapide, 10 + 14 s ou 10 + 2 + 6 s avec le badge.
    target = dict(minutes=1, tolerance_s=0, min_fast_s=18, min_kinds=2, max_hot=1,
                  min_distance=60, min_decisions=2)
    shortcut = dict(action="dévier", distance=16, active_s=20, pressure=2)
    reward = dict(id="badge", at="a", target="b", clue="voyant", action="prendre", distance=4,
                  active_s=2, pressure=1, min_net_s=12, min_relief=1,
                  unlock=dict(action="présenter", distance=8, active_s=8, pressure=0))
    return dict(name="Pompe", unit="m", speed=2, fast_speed=4, targets=[target], rewards=[reward],
                stages=[stage("a",20,10), stage("b",40,20,4,escape=shortcut)])


class Expedition(unittest.TestCase):
    def test_estuaire_duration_and_order(self):
        spec = sample("expedition")
        saved = deepcopy(spec)
        r = expedition.audit(spec)
        self.assertEqual(spec, saved)
        self.assertEqual((r["status"],r["complete"]), ("within_model",True))
        self.assertEqual([f["minutes"] for f in r["formats"]], [20,45,60,90])
        self.assertGreater(r["rejected"]["prerequisite"], 0)
        fixed = {s["id"] for s in spec["stages"] if s.get("fixed")}
        for f in r["formats"]:
            with self.subTest(minutes=f["minutes"]):
                seen, elapsed = set(), 0
                for s in f["timeline"]:
                    self.assertLessEqual(set(s.get("needs",[])), seen)
                    self.assertNotIn(s["id"], seen)
                    seen.add(s["id"])
                    self.assertEqual(s["begin_s"], elapsed)
                    self.assertEqual(s["travel_s"], ceil(s["distance"]/spec["speed"]))
                    elapsed += s["travel_s"]+s["active_s"]
                    self.assertEqual(s["end_s"], elapsed)
                self.assertLessEqual(fixed, seen)
                self.assertEqual(elapsed, f["active_s"])
                self.assertEqual(elapsed, f["minutes"]*60)
                self.assertEqual(sum(s["time_s"] for s in f["speedrun"]), f["fast_s"])
                self.assertEqual(sum(s["distance"] for s in f["timeline"]), f["distance"])
                self.assertIn(f"{f['minutes']} min", expedition.render(r))

    def test_net_savings_are_measured_against_best_existing_option(self):
        f = expedition.audit(mission())["formats"][0]
        badge, = f["rewards"]
        self.assertEqual((badge["cost_s"],badge["net_s"],badge["relief"],badge["fast_gain_s"]),
                         (4,12,1,6))
        self.assertTrue(badge["viable"])
        self.assertEqual((f["active_s"],f["fast_s"],f["decisions"]), (60,18,2))
        self.assertEqual([(a["at"],a["action"],a["time_s"]) for a in f["speedrun"]],
                         [("a","activer a",10), ("a","prendre",2), ("b","présenter",6)])

    def test_slow_reward_earns_relief_but_is_not_on_fast_route(self):
        d = mission()
        d["rewards"][0]["unlock"]["active_s"] = 24
        d["rewards"][0]["min_net_s"] = 0
        r = expedition.audit(d)
        f, = r["formats"]
        self.assertFalse(r["issues"])
        self.assertEqual(f["rewards"][0]["net_s"], -4)
        self.assertEqual([s["action"] for s in f["speedrun"]], ["activer a","dévier"])
        self.assertEqual(f["fast_s"], 24)
        for key, value in (("min_net_s",1),("min_relief",2)):
            weak = deepcopy(d)
            weak["rewards"][0][key] = value
            self.assertEqual(codes(expedition.audit(weak)), {"WEAK_REWARD"})

    def test_detour_only_when_both_endpoints_retained(self):
        for endpoint in ("at","target"):
            with self.subTest(endpoint=endpoint):
                d = mission()
                d["stages"].insert(1, stage("x",60,30,3))
                d["rewards"][0][endpoint] = "x"
                target = d["targets"][0]
                target["min_decisions"] = 1
                d["targets"].append(dict(target,minutes=2))
                short,long = expedition.audit(d)["formats"]
                self.assertEqual(short["rewards"], [])
                self.assertEqual((short["fast_s"],short["decisions"]), (24,1))
                self.assertEqual(len(long["rewards"]), 1)
                self.assertEqual(len(long["timeline"]), 3)

    def test_fixed_requires_transitive_prerequisites(self):
        d = mission()
        d["stages"][1:1] = [stage("x",20,10), stage("y",20,10,needs=["x"]),
                             stage("z",20,10,needs=["y"],fixed=True)]
        d["targets"][0]["minutes"] = 2
        r = expedition.audit(d)
        self.assertEqual((r["complete"],r["tested"]), (True,1))
        self.assertEqual([s["id"] for s in r["formats"][0]["timeline"]], list("axyzb"))

    def test_exact_budget_vs_incomplete_search(self):
        d = mission()
        d["stages"].insert(1, stage("x",60,30))
        d["targets"].append(dict(d["targets"][0],minutes=2))
        d["max_states"] = 1
        r = expedition.audit(d)
        self.assertEqual(codes(r), {"MISSION_LIMIT"})
        self.assertEqual((r["complete"],r["tested"],len(r["formats"])), (False,1,1))
        d["max_states"] = 2
        r = expedition.audit(d)
        self.assertEqual((r["complete"],r["tested"],len(r["formats"])), (True,2,2))
        self.assertFalse(r["issues"])

    def test_constraints_and_decision_deduplication(self):
        d = mission()
        d["stages"][0].update(pressure=4,escape=dict(action="autre",distance=25,active_s=10,pressure=1))
        d["targets"][0].update(min_fast_s=19,min_distance=61,min_decisions=3,min_kinds=3)
        r = expedition.audit(d)
        self.assertEqual(codes(r), {"NO_MISSION"})
        self.assertEqual(set(r["rejected"]), {"intensity","variety","fast","distance","decisions"})
        self.assertEqual(r["formats"], [])
        d["targets"][0] = dict(mission()["targets"][0],max_hot=2)
        self.assertEqual(expedition.audit(d)["formats"][0]["decisions"], 2)

    def test_inclusive_tolerance_and_rounding(self):
        d = mission()
        d["stages"][0].update(distance=20.1,active_s=11)
        self.assertEqual(expedition.audit(d)["rejected"], {"duration":1})
        d["targets"][0]["tolerance_s"] = 2
        f, = expedition.audit(d)["formats"]
        self.assertEqual((f["active_s"],f["fast_s"]), (62,19))

    def test_equal_duration_prefers_more_choices(self):
        d = mission()
        d["targets"][0]["minutes"] = 2
        d["stages"][1:1] = [stage("x",60,30), stage("y",60,30,escape=dict(
            action="ramer",distance=60,active_s=24,pressure=2))]
        r = expedition.audit(d)
        self.assertEqual(r, expedition.audit(deepcopy(d)))
        self.assertEqual(r["valid"], 2)
        self.assertEqual([s["id"] for s in r["formats"][0]["timeline"]], ["a","y","b"])

    def test_invalid_inputs(self):
        for location, changes in (
            ((),dict(max_states=True)), ((),dict(fast_speed=1)), ((),dict(speed=float("nan"))),
            (("stages",0),dict(needs=["b"])), (("stages",1),dict(id="a")),
            (("stages",1),dict(action=" ACTIVER A",effect="Ouvrir a ")),
            (("stages",1,"escape"),dict(action="activer b")),
            (("targets",0),dict(tolerance_s=60)), (("stages",1),dict(distance=0,active_s=0)),
            (("rewards",0),dict(at="b")), (("rewards",0),dict(min_net_s=0,min_relief=0)),
            (("rewards",0,"unlock"),dict(pressure=6)),
            ((),dict(targets=mission()["targets"]*2)), ((),dict(rewards=mission()["rewards"]*2))
        ):
            d = node = mission()
            for item in location:
                node = node[item]
            node.update(changes)
            with self.subTest(location=location,changes=changes), self.assertRaises(ValueError):
                expedition.audit(d)


def room_plan():
    return dict(name="Sas", size=[9,9], cell_m=1, start="a", exit="b",
                rooms={k:dict(pos=[i,0], label=k, shape="hall", purpose="passage", map_board=True)
                       for i,k in enumerate("ab")},
                links=[dict(a="a",b="b",needs=["cle"])],
                goals={"cle":dict(room="a",at=[5,4],use_ms=101),
                       "note":dict(room="a",at=[3,3],use_ms=40)},
                required=["cle"],targets=dict(step_ms=500,rush_step_ms=200,min_ms=0,rush_min_ms=0,stealth=True))


def settings():
    return dict(seeds=[1,2],radius=1,max_steps=100,min_finish_pct=100,max_repeat_pct=100)


class Agents(unittest.TestCase):
    def test_estuaire_replay_and_visibility(self):
        layout = blockout.audit(sample("blockout"))
        config = sample("bot-settings")
        report = agentsim.simulate(layout,config)
        self.assertEqual(report["source"], "synthetic")
        self.assertEqual(report["success_pct"], 100)
        self.assertEqual(len(report["runs"]), 3+len(config["seeds"]))
        self.assertIn("Expert", agentsim.render(report))
        expert,stealth = report["runs"][:2]
        self.assertEqual(expert["time_ms"], layout["rush"]["time_ms"])
        self.assertEqual(stealth["time_ms"], layout["stealth"]["time_ms"])
        self.assertGreater(expert["exposed_steps"], 0)
        self.assertEqual(stealth["exposed_steps"], 0)
        observed = {tuple(p) for e in layout["enemies"] for p in [e["at"],*e["visible"]]}
        for row in report["runs"]:
            path = row["path"]
            self.assertEqual((path[0],path[-1]), (layout["start"],layout["exit"]))
            self.assertFalse(row["missing"])
            self.assertEqual(row["exposed_steps"], sum(tuple(p) in observed for p in path[1:]))
            for (x,y),(a,b) in zip(path,path[1:]):
                self.assertEqual(abs(x-a)+abs(y-b),1)
                self.assertNotIn(layout["grid"][b][a],"#F")

    def test_costs_profiles_and_logs(self):
        spec = dict(layout=room_plan(),config=settings())
        saved = deepcopy(spec)
        r = agentsim.audit(spec)
        self.assertEqual(spec, saved)
        self.assertEqual(r, agentsim.audit(saved))
        self.assertEqual((r["status"],r["success_pct"]), ("within_model",100))
        self.assertEqual([a["time_ms"] for a in r["runs"][:3]], [1850,4601,6641])
        self.assertEqual(r["median_ms"], 7641)
        for row in r["runs"]:
            log = row["session"]
            self.assertEqual((log["source"],log["outcome"]), ("bot","completed"))
            summary,issues = sessions.summarize(log,dict(min_main_ms=1,min_targets=1,
                                                       max_same=1,max_gap_ms=10000))
            self.assertFalse(issues)
            self.assertEqual(summary["times_ms"]["main"], row["time_ms"])
            expected = {"cle"} if row["id"] in ("Expert","Discret") else {"cle","note"}
            self.assertEqual({a["target"] for a in summary["actions"]}, expected)

    def test_cutoff_truncates_actions_and_elapsed_time(self):
        d = room_plan()
        d["goals"]["cle"]["at"] = [6,4]
        r = agentsim.audit(dict(layout=d,config=dict(settings(),max_steps=1)))
        self.assertEqual(codes(r), {"BOT_STEPS","BOT_LOST"})
        self.assertIsNone(r["median_ms"])
        self.assertEqual(r["success_pct"], 0)
        for row in r["runs"]:
            self.assertEqual((row["steps"],row["missing"],row["arrived"]), (1,["cle"],False))
            self.assertEqual(row["time_ms"], 200 if row["id"]=="Expert" else 500)
            self.assertEqual(row["session"]["outcome"], "abandoned")
            self.assertNotIn("action", row["session"]["spans"][0])
        last = agentsim.audit(dict(layout=d,config=dict(settings(),max_steps=2)))["runs"][0]
        self.assertEqual((last["time_ms"],last["missing"]), (450,[]))
        self.assertEqual(last["session"]["spans"][-1]["action"]["target"], "cle")

    def test_one_step_before_and_exactly_at_exit(self):
        d = room_plan()
        del d["goals"]["note"]
        short = agentsim.audit(dict(layout=d,config=dict(settings(),max_steps=8)))
        self.assertTrue(all(not row["arrived"] for row in short["runs"]))
        exact = agentsim.audit(dict(layout=d,config=dict(settings(),max_steps=9)))
        self.assertFalse(exact["issues"])
        self.assertTrue(all(row["arrived"] for row in exact["runs"]))

    def test_thresholds_are_inclusive_and_can_flag_simultaneously(self):
        layout = blockout.audit(room_plan())
        config = dict(settings(),min_speedrun_ms=1850,max_discovery_steps=15)
        baseline = agentsim.simulate(layout,config)
        config["max_repeat_pct"] = baseline["max_repeat_pct"]
        self.assertGreater(config["max_repeat_pct"],0)
        self.assertFalse(agentsim.simulate(layout,config)["issues"])
        config.update(max_repeat_pct=0,min_speedrun_ms=1851,max_discovery_steps=14)
        self.assertEqual(codes(agentsim.simulate(layout,config)), {"BOT_SHORT","BOT_WANDER","BOT_REPEAT"})

    def test_bypass_and_inaccessible_key(self):
        d = room_plan()
        del d["links"][0]["needs"]
        r = agentsim.audit(dict(layout=d,config=settings()))
        self.assertTrue({"BYPASS","BOT_BYPASS"} <= codes(r))
        self.assertEqual(r["runs"][0]["missing"], ["cle"])
        d = room_plan()
        d["goals"]["cle"]["room"] = "b"
        r = agentsim.audit(dict(layout=d,config=settings()))
        self.assertTrue({"EXIT_BLOCKED","BOT_NO_PATH","BOT_LOST"} <= codes(r))
        self.assertTrue(all(row["missing"]==["cle"] and not row["arrived"] for row in r["runs"]))

    def test_replay_rejects_illegal_actions_and_steps(self):
        layout = blockout.audit(room_plan())
        route = layout["rush"]
        path = route["path"]
        action = dict(step=1,id="cle")
        for cells,actions in (
            ([],[]), (path[1:],[]), (path[:1]+path[2:],[]), (path,[]),
            (path,[action,action]), (path,[dict(action,id="inconnu")]),
            (path,[dict(action,step=0)]), (path,[dict(action,step=len(path))]),
            (path+[path[-2]],[action]), (path[:1]+[[4,3],[4,2],[4,1],[4,0]],[]),
        ):
            with self.subTest(path=cells,actions=actions), self.assertRaises(ValueError):
                agentsim.replay(layout,"Expert","direct",dict(path=cells,actions=actions),set(),100)
        layout["grid"][4] = layout["grid"][4][:6]+"F"+layout["grid"][4][7:]
        with self.assertRaises(ValueError):
            agentsim.replay(layout,"Expert","direct",route,set(),100)

    def test_discovery_recalls_door_when_key_taken_far_away(self):
        plan = dict(name="Écluse",grid=[".D...",".####",".####"],size=[5,3],sections={},
                    start=[0,0],exit=[4,0],keys={"cle":dict(at=[0,2],use_ms=0)},required=["cle"],
                    locks=[dict(at=[1,0],needs=["cle"])],targets=dict(step_ms=500))
        route = agentsim.discover(plan,7,1,8)
        self.assertEqual(route["actions"], [dict(id="cle",step=2)])
        self.assertEqual(route["path"], [[0,0],[0,1],[0,2],[0,1],[0,0],[1,0],[2,0],[3,0],[4,0]])
        row = agentsim.replay(plan,"Début","discovery",route,{(0,1)},8)
        self.assertEqual((row["repeat_pct"],row["exposed_steps"],row["time_ms"]), (25,2,4000))
        self.assertTrue(row["arrived"])

    def test_no_move_is_not_a_completed_session(self):
        plan = dict(grid=[".#."],size=[3,1],sections={},start=[0,0],exit=[2,0],
                    keys={},locks=[],required=[],targets=dict(step_ms=500))
        route = agentsim.discover(plan,0,1,10)
        row = agentsim.replay(plan,"Début","discovery",route,set(),10)
        self.assertEqual((row["steps"],row["time_ms"],row["repeat_pct"]), (0,0,0))
        self.assertFalse(row["arrived"])
        self.assertIsNone(row["session"])

    def test_unproven_route_and_exposure(self):
        layout = blockout.audit(room_plan())
        layout.update(complete=False,enemies=[dict(at=[5,4],visible=[[6,4]])])
        r = agentsim.simulate(layout,settings())
        self.assertEqual(codes(r), {"BOT_LIMIT","BOT_EXPOSED"})
        self.assertEqual(r["runs"][1]["exposed_steps"], 2)

    def test_invalid_config(self):
        for key,bad in (("seeds",[]),("seeds",[1,1]),("seeds",[True]),("seeds",list(range(25))),
                        ("radius",0),("radius",17),("max_steps",10001),("max_steps",1.5),
                        ("min_finish_pct",101),("max_repeat_pct",-1),("max_discovery_steps",0),
                        ("min_speedrun_ms",-1),("unknown",True)):
            with self.subTest(key=key,bad=bad), self.assertRaises(ValueError):
                agentsim.validate(dict(settings(),**{key:bad}))


if __name__ == "__main__":
    unittest.main()
