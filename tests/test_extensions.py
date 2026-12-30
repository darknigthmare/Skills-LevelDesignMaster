from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import audit as graph
import extensions


def example():
    return json.loads((SKILL / "assets" / "extensions.json").read_text(encoding="utf-8"))


def option(key, edge="AB", cost=2, distance=16, play=4):
    return dict(edge=list(edge), cost=cost,
                steps=[dict(id=key, zone="Quai", choice="Actionner le levier ou pousser la caisse",
                            effect="Le passage choisi se libère", distance=distance,
                            play_s=play, rush_play_s=0)])


def short_plan():
    base = dict(name="Essai", unit="m", speed=1, rush_speed=2, start="A", exit="C",
                nodes={k: dict(zone=k) for k in "ABC"}, main=list("ABC"),
                targets=dict(main_min_s=40, main_max_s=100, rush_min_s=18),
                edges=[{"from": a, "to": b, "distance": 10} for a, b in ("AB", "BC")])
    return dict(name="Darse", base=base, budget=2, options={"Jetée": option("J")})


def codes(r):
    return {i["code"] for i in r["issues"]}


class Extensions(unittest.TestCase):
    def assert_replay(self, result):
        proposal = result["proposal"]
        expanded = json.loads(json.dumps(proposal["plan"], allow_nan=False))
        actual = graph.audit(expanded)
        self.assertEqual(actual["issues"], [])
        self.assertEqual(proposal["after"], dict(main_s=actual["routes"]["main"]["active_s"],
                                                 rush_s=actual["routes"]["rush"]["active_s"],
                                                 distance=actual["routes"]["main"]["distance"],
                                                 half_s=actual["sensitivity"]["half_action_time_s"],
                                                 issues=[]))

    def test_example_reaudits_and_leaves_input_unchanged(self):
        plan = example()
        source = deepcopy(plan)
        report = extensions.audit(plan)
        self.assertEqual(plan, source)
        self.assertEqual(report["status"], "within_model")
        self.assertEqual((report["tested"], report["feasible"]), (12, 3))
        self.assertEqual(report["proposal"]["chosen"], ["Darse", "Digue"])
        self.assertEqual(report["proposal"]["cost"], 7)
        self.assertEqual(report["before"]["distance"], 120)
        self.assertEqual(report["proposal"]["after"]["distance"], 720)
        self.assertEqual(report["proposal"]["plan"]["targets"], plan["base"]["targets"])
        self.assert_replay(report)

    def test_do_not_extend_an_already_good_plan(self):
        p = short_plan()
        p["base"]["targets"].update(main_min_s=20, rush_min_s=10)
        p["budget"] = 0
        r = extensions.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual(r["feasible"], 2)
        self.assertEqual(r["proposal"], dict(chosen=[], plan=p["base"], cost=0, after=r["before"]))
        self.assertIn("conserver le plan actuel", extensions.render(r))
        self.assert_replay(r)

    def test_budget_does_not_hide_minimum_cost_proposal(self):
        p = short_plan()
        p["budget"] = 1
        r = extensions.audit(p)
        self.assertEqual(codes(r), {"EXTENSION_COST"})
        self.assertEqual(r["proposal"]["cost"], 2)
        self.assert_replay(r)
        p["budget"] = 2
        self.assertFalse(extensions.audit(p)["issues"])

    def test_shortcut_can_still_bypass_objective_and_finish_too_fast(self):
        p = short_plan()
        p["base"]["nodes"]["B"]["objective"] = True
        p["base"]["edges"].append({"from": "A", "to": "C", "distance": 4, "optional": True})
        r = extensions.audit(p)
        self.assertEqual(codes(r), {"NO_EXTENSION"})
        self.assertEqual(r["rejected_by"]["RUSH"], 2)
        self.assertEqual(r["rejected_by"]["BYPASS"], 2)
        self.assertEqual(r["before"]["rush_s"], 2)
        self.assertIsNone(r["proposal"])

    def test_preserve_prerequisites_speeds_wait_and_exploration(self):
        p = example()
        base = p["base"]
        base["explore"] = list(base["main"])
        base["edges"][1].update(needs=["écluse"], speed=3, rush_speed=6, wait_s=11)
        r = extensions.audit(p)
        self.assert_replay(r)
        expanded = r["proposal"]["plan"]
        self.assertEqual(expanded["main"], expanded["explore"])
        self.assertEqual(expanded["main"][3:7], ["écluse", "pompe", "ponton", "tour"])
        for leg in expanded["edges"][3:6]:
            self.assertEqual(leg["needs"], ["écluse"])
            self.assertEqual((leg["speed"], leg["rush_speed"]), (3, 6))
        self.assertEqual(sum(e.get("wait_s", 0) for e in expanded["edges"]), 11)
        self.assertEqual(expanded["edges"][3]["action"], p["options"]["Digue"]["steps"][0]["choice"])
        self.assertEqual(expanded["nodes"]["pompe"]["beat"], p["options"]["Digue"]["steps"][0]["effect"])

    def test_locked_prerequisite_stays_locked(self):
        p = short_plan()
        p["base"]["edges"][0]["needs"] = ["B"]
        r = extensions.audit(p)
        self.assertEqual(codes(r), {"NO_EXTENSION"})
        for code in ("NO_EXIT", "LOCKED_EDGE", "INVALID_ROUTE"):
            self.assertEqual(r["rejected_by"][code], 2)
        self.assertIsNone(r["before"]["main_s"])
        self.assertIsNone(r["before"]["rush_s"])

    def test_alternatives_on_one_edge_cannot_stack(self):
        p = short_plan()
        p["options"] = {k: option(k, distance=8, play=2) for k in "XY"}
        r = extensions.audit(p)
        self.assertEqual((r["tested"], r["feasible"]), (3, 0))
        self.assertEqual(codes(r), {"NO_EXTENSION"})

    def test_ties_prefer_fewer_options_then_resilience_then_name(self):
        p = short_plan()
        p["options"] = dict(X=option("X", distance=20),
                            Y=option("Y", distance=20),
                            W=option("W", distance=16),
                            V=option("V", cost=1, distance=15, play=1),
                            U=option("U", edge="BC", cost=1, distance=15, play=1))
        for keys in ("XYWVU", "UVWYX"):
            p["options"] = {k: p["options"][k] for k in keys}
            r = extensions.audit(p)
            self.assertEqual(r["proposal"]["chosen"], ["X"])
            self.assert_replay(r)

    def test_half_time_threshold_counts_only_play_not_wait(self):
        p = short_plan()
        p["base"]["edges"][0]["wait_s"] = 100
        p["min_half_s"] = 38
        r = extensions.audit(p)
        self.assertEqual(r["proposal"]["after"]["half_s"], 38)
        self.assert_replay(r)
        p["min_half_s"] = 39
        r = extensions.audit(p)
        self.assertEqual(codes(r), {"NO_EXTENSION"})
        self.assertEqual(r["rejected_by"]["HALF_SHORT"], 2)

    def test_invalid_steps_and_optional_edge(self):
        p = short_plan()
        for change in (dict(options={}), dict(budget=False), dict(budget=-1), dict(extra=42),
                       dict(options={"X": option("X", "AC")}), dict(options={"X": option("A")}),
                       dict(options={"X": option("Y"), "Z": option("Y")}),
                       dict(options={"X": option("X", cost=0)})):
            with self.assertRaises(ValueError):
                extensions.audit(dict(p, **change))
        for change in (dict(distance=0), dict(play_s=0), dict(rush_play_s=5), dict(effect=""),
                       dict(choice=" "), dict(delay=1)):
            candidate = deepcopy(p)
            candidate["options"]["Jetée"]["steps"][0].update(change)
            with self.assertRaises(ValueError):
                extensions.audit(candidate)
        p["base"]["edges"][0]["optional"] = True
        with self.assertRaises(ValueError):
            extensions.audit(p)

    def test_bound_number_of_combinations(self):
        p = short_plan()
        path = [str(i) for i in range(14)]
        p["base"].update(main=path, start=path[0], exit=path[-1],
                         nodes={k: dict(zone=k) for k in path},
                         edges=[{"from": a, "to": b, "distance": 1} for a, b in zip(path, path[1:])])
        p["options"] = {a: option("s"+a, [a, b]) for a, b in zip(path, path[1:])}
        with self.assertRaises(ValueError):
            extensions.audit(p)
        del p["options"]["12"]
        self.assertEqual(len(extensions.prepare(p)), 12)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "extension.json"
            cmd = [sys.executable, "scripts/extensions.py", str(file)]
            for data, code in ((example(), 0), (dict(short_plan(), budget=0), 1), ({}, 2)):
                file.write_text(json.dumps(data), encoding="utf-8-sig")
                run = subprocess.run(cmd+["--json"], cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code < 2:
                    self.assert_replay(json.loads(run.stdout))
            run = subprocess.run(cmd[:-1]+["assets/extensions.json"], cwd=SKILL,
                                 capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("Darse", run.stdout)


if __name__ == "__main__":
    unittest.main()
