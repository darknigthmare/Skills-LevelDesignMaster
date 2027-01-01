import copy
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0,str(SKILL/"scripts"))
import crisis


def sample():
    return json.loads((SKILL/"assets/crisis.json").read_text(encoding="utf-8"))


def replay(spec, *keys):
    s = crisis.start(spec)
    for k in keys:
        s = crisis.step(spec,s,k,revision=s["revision"])
    return s


def codes(result):
    return {i["code"] for i in result["issues"]}


def gate():
    return dict(name="Ponton", build="dev", start="a", locations={"a":"Quai","b":"Bac"},
                initial=["pont"], required=[], deadline_ms=30, reaction_ms=2, rewards={}, events=[
                    dict(id="rupture",label="Arrachement",at_ms=14,remove=["pont"])],
                actions={"fuir":dict(label="Courir",ms=5,needs=["pont"],signal=dict(
                    at_ms=2,until_ms=20,label="Alerte"),**{"from":"a","to":"b"})},
                outcomes={"bac":dict(label="Fin",at="b")})


class Crisis(unittest.TestCase):
    def test_outcomes(self):
        spec = sample()
        r = crisis.audit(spec)
        self.assertEqual((r["states"],r["transitions"]),(34,33))
        self.assertEqual(r["issues"],[])
        self.assertTrue(all(n["can_finish"] for n in r["graph"]))
        self.assertEqual(r["outcomes"]["bac"]["at_ms"],44100)
        self.assertEqual(r["outcomes"]["aérien"]["at_ms"],54400)
        self.assertEqual(r["fastest"]["active_ms"],36100)
        self.assertEqual(r["best_score"]["points"],130)
        self.assertEqual(r["best_score"]["at_ms"],49700)
        self.assertIn("traverser",crisis.render(r))
        for key,witness in r["outcomes"].items():
            self.assertEqual(witness["at_ms"],witness["active_ms"]+witness["wait_ms"])
            saved = replay(spec,*witness["order"])
            self.assertEqual(saved["state"]["outcome"],key)
            self.assertEqual(saved["state"]["points"],100)
            self.assertEqual(saved["state"]["at_ms"],witness["at_ms"])
            self.assertFalse(crisis.options(spec,saved))

    def test_replay_each_graph_edge(self):
        s = sample()
        r = crisis.audit(s)
        by_id = {0:crisis.start(s)}
        for node in r["graph"]:
            saved = by_id[node["id"]]
            self.assertTrue(all(node[k]==v for k,v in saved["state"].items()))
            options = crisis.options(s,saved)
            self.assertEqual(len(options),len(node["choices"]))
            for option,edge in zip(options,node["choices"]):
                nxt = crisis.step(s,saved,edge["action"])
                self.assertEqual(nxt["state"],option["state"])
                self.assertEqual(nxt["state"]["points"]-saved["state"]["points"],edge["gain"])
                self.assertEqual(nxt["state"]["at_ms"]-saved["state"]["at_ms"],edge["wait_ms"]+edge["active_ms"])
                self.assertEqual(nxt,crisis.load(s,crisis.dump(s,nxt)))
                by_id[edge["target"]] = nxt

    def test_real_deadline(self):
        s = gate()
        s["events"] = []
        s["deadline_ms"] = 9
        self.assertTrue(crisis.audit(s)["possible"])
        s["deadline_ms"] -= 1
        r = crisis.audit(s)
        self.assertFalse(r["possible"])
        self.assertEqual(r["trap"]["path"],[0])
        self.assertEqual(codes(r),{"CRISIS_TIMING","CRISIS_DEAD","CRISIS_ENDING"})

    def test_signal_window(self):
        s = gate()
        s["actions"]["fuir"]["signal"]["until_ms"] = 9
        self.assertEqual(crisis.audit(s)["graph"][0]["choices"][0]["margin_ms"],0)
        s["reaction_ms"] += 1
        self.assertEqual(crisis.audit(s)["graph"][0]["blocked"]["fuir"],"window")

    def test_incident_wins_tie(self):
        s = gate()
        saved = crisis.start(s)
        edge = crisis.options(s,saved)[0]
        self.assertEqual((edge["closing_event"],edge["margin_ms"]),("rupture",4))
        self.assertTrue(crisis.step(s,saved,"fuir",delay_ms=8)["state"]["success"])
        with self.assertRaisesRegex(ValueError,"interrupted"):
            crisis.step(s,saved,"fuir",delay_ms=9)
        self.assertEqual(saved,crisis.start(s))

    def test_mid_action_interruption_not_cleared_by_restore(self):
        s = gate()
        s["events"][0]["at_ms"] = 6
        s["events"].append(dict(id="réparer",label="Réparer",at_ms=7, grant=["pont"]))
        self.assertFalse(crisis.audit(s)["possible"])
        saved = crisis.start(s)
        self.assertTrue(crisis.step(s,saved,"fuir",delay_ms=8)["state"]["success"])

    def test_choices_change_outcome(self):
        s = sample()
        partial = ("secourir","relancer","dévier","balise")
        early = replay(s,"traverser",*partial)
        late = replay(s,"contourner",*partial)
        self.assertEqual([o["action"] for o in crisis.options(s,early)],["embarquer","échelle"])
        self.assertEqual([o["action"] for o in crisis.options(s,late)],["échelle"])
        dock = crisis.step(s,early,"embarquer")
        self.assertEqual(dock["state"]["remaining_ms"],16300)
        roof = crisis.step(s,crisis.step(s,late,"échelle"),"treuiller")
        self.assertEqual(roof["state"]["remaining_ms"],1600)
        self.assertEqual(roof["state"]["points"],130)
        self.assertIn("ponton arraché",roof["state"]["flags"])

    def test_optional_crue_and_drain(self):
        s = sample()
        early = replay(s,"traverser","secourir","relancer")
        late = replay(s,"contourner","secourir","relancer")
        early_edge = next(e for e in crisis.options(s,early) if e["action"]=="dévier")
        late_edge = next(e for e in crisis.options(s,late) if e["action"]=="dévier")
        self.assertNotIn("crue",early_edge["events"])
        self.assertIn("crue",late_edge["events"])
        self.assertNotIn("galerie noyée",late_edge["state"]["flags"])
        self.assertIn("galerie sèche",late_edge["state"]["flags"])
        protected = crisis.step(s,crisis.step(s,early,"dévier"),None,delay_ms=5000)
        self.assertNotIn("galerie noyée",protected["state"]["flags"])

    def test_idempotence_and_revision(self):
        s = sample()
        after = replay(s,"traverser","secourir","relancer")
        self.assertEqual(crisis.step(s,after,"secourir",revision=1),after)
        self.assertEqual(crisis.step(s,after,"traverser",revision=0),after)
        for kwargs in ({"revision":7},{"revision":True},{"revision":1,"delay_ms":1},{"revision":2}):
            with self.assertRaises(ValueError):
                crisis.step(s,after,"secourir",**kwargs)
        self.assertEqual(after["state"]["points"],100)

    def test_repeatable_rewards_once(self):
        s = gate()
        s["events"] = []
        s["rewards"] = {"part":10}
        s["actions"]["fuir"]["reward"] = "part"
        s["actions"]["signal"] = {"from":"a","to":"a","ms":6,"repeatable":True,
                                   "label":"Récupérer la part","reward":"part"}
        done = replay(s,"signal","signal","fuir")
        self.assertEqual(done["state"]["points"],10)
        self.assertEqual(done["state"]["rewards"],["part"])

    def test_save_rejects_tampering(self):
        s = sample()
        saved = replay(s,"contourner","secourir")
        for changed in (dict(points=999),dict(at_ms=True),dict(flags=["intrus"]),dict(remaining_ms=0)):
            corrupt = copy.deepcopy(saved)
            corrupt["state"].update(changed)
            with self.assertRaises(ValueError):
                crisis.load(s,json.dumps(corrupt))
        with self.assertRaises(ValueError):
            crisis.load(s,'{"revision":0,"revision":0}')
        with self.assertRaises(ValueError):
            crisis.load(dict(s,build="nouveau"),crisis.dump(s,saved))
        with self.assertRaises(ValueError):
            crisis.load(dict(s,deadline_ms=75000),crisis.dump(s,saved))

    def test_clock(self):
        now = [0]
        s = sample()
        clock = crisis.Live(s,clock=lambda:now[0])
        now[0] = 6_000_000_000
        self.assertIn("passerelle rompue",clock.snapshot()["state"]["flags"])
        self.assertEqual(clock.snapshot()["state"]["remaining_ms"],60000)
        with self.assertRaises(ValueError):
            clock.act("traverser")
        self.assertEqual(clock.act("contourner")["state"]["at_ms"],16500)
        now[0] += 90_000_000_000
        expired = clock.snapshot()
        self.assertTrue(expired["state"]["expired"])
        self.assertEqual(expired["state"]["remaining_ms"],0)
        self.assertEqual(crisis.options(s,expired),[])

    def test_resume_clock_cue(self):
        now = [0]
        s = gate()
        clock = crisis.Live(s,clock=lambda:now[0])
        now[0] += 3_000_000
        paused = crisis.load(s,crisis.dump(s,clock.snapshot()))
        resumed = crisis.Live(s,paused,clock=lambda:now[0])
        self.assertEqual(resumed.act("fuir")["state"]["at_ms"],9)

    def test_bypass(self):
        s = sample()
        s["actions"]["fuite"] = {"label":"Partir seul","from":"vigie","to":"aérien","ms":500}
        r = crisis.audit(s)
        self.assertEqual(codes(r),{"CRISIS_BYPASS"})
        self.assertEqual(r["bypasses"]["aérien"]["order"],["fuite"])
        self.assertEqual(r["fastest"]["at_ms"],44100)

    def test_dead_end_with_other_exit_available(self):
        s = sample()
        del s["actions"]["échelle"]
        r = crisis.audit(s)
        self.assertTrue(r["possible"])
        self.assertEqual(codes(r),{"CRISIS_DEAD"})
        self.assertEqual(r["trap"]["order"],["contourner","secourir","relancer","dévier","balise"])
        self.assertFalse(r["graph"][r["dead_ends"][0]]["can_finish"])

    def test_limit_no_false_impossibility(self):
        r = crisis.audit(dict(sample(),max_states=2))
        self.assertEqual(codes(r),{"CRISIS_LIMIT"})
        self.assertIsNone(r["possible"])
        self.assertIsNone(r["graph"][0]["can_finish"])
        self.assertIsNone(r["dead_ends"])
        self.assertFalse(r["complete"])

    def test_invalid(self):
        for mutation in (dict(initial=["courant","courant"]),dict(deadline_ms=True),dict(start="bac"),
                         dict(permanent=["courant"]),dict(required=["mal orthographié"]),
                         dict(rewards={"balise":-1}),dict(actions=[]),dict(reaction_ms=0.5),
                         dict(events=list(reversed(sample()["events"])))):
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                crisis.audit(dict(sample(),**mutation))

    def test_timing_oracle(self):
        rng = random.Random(37)
        for _ in range(125):
            s = gate()
            act = s["actions"]["fuir"]
            cue = act["signal"]
            s["reaction_ms"] = rng.randrange(8)
            act["ms"] = rng.randrange(1,8)
            cue["at_ms"] = rng.randrange(10)
            cue["until_ms"] = rng.randrange(12,31)
            s["events"][0]["at_ms"] = rng.randrange(1,31)
            s["deadline_ms"] = rng.randrange(1,31)
            slots = [t for t in range(31) if t >= cue["at_ms"]+s["reaction_ms"] and
                     t+act["ms"] <= min(cue["until_ms"],s["deadline_ms"]) and
                     t+act["ms"] < s["events"][0]["at_ms"]]
            r = crisis.audit(s)
            self.assertEqual(r["possible"],bool(slots))
            if slots:
                edge = r["graph"][0]["choices"][0]
                self.assertEqual(edge["depart_ms"],slots[0])
                self.assertEqual(edge["margin_ms"],slots[-1]-slots[0])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"sauvetage.json"
            for data,code in [(sample(),0),(dict(sample(),deadline_ms=12000),1),({},2)]:
                file.write_text(json.dumps(data),encoding="utf-8")
                r = subprocess.run([sys.executable,str(SKILL/"scripts/crisis.py"),str(file),"--json"],
                                   capture_output=True,encoding="utf-8")
                self.assertEqual(r.returncode,code)
                if code < 2:
                    self.assertIn("graph",json.loads(r.stdout))


if __name__ == "__main__":
    unittest.main()
