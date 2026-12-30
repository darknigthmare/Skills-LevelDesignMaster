import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import sessions


def sample(name="sessions"):
    return json.loads((SKILL / "assets" / (name + ".json")).read_text(encoding="utf-8"))


def span(end, mode="main", zone="A", verb=None, target="panneau", effect="allumé"):
    item = dict(until_ms=end, zone=zone, mode=mode)
    if verb is not None:
        item["action"] = dict(verb=verb, target=target, effect=effect)
    return item


def document(spans, outcome="completed", **limits):
    targets = dict(min_main_ms=1, min_targets=0, max_same=2, max_gap_ms=1000)
    targets.update(limits)
    item = dict(id="1", profile="discovery", source="new_player", outcome=outcome, spans=spans)
    return dict(name="Test", build="b1", source="synthetic", targets=targets, attempts=[item])


def codes(r):
    return {i["code"] for i in r["issues"]}


class Sessions(unittest.TestCase):
    def test_examples_are_interoperable(self):
        spec = sample()
        r = sessions.audit(spec)
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["completed"], 3)
        self.assertEqual(r["runs"], sample("benchmarks")["candidate"]["runs"])
        first = r["attempts"][0]
        self.assertEqual(first["areas_ms"], {"atelier": 100000, "canal": 152000, "écluse": 130000})
        self.assertEqual(first["longest_gap_ms"], 79000)
        self.assertEqual([a["at_ms"] for a in first["actions"]],
                         [42000, 100000, 173000, 252000, 320000, 382000])
        self.assertIn("A01", sessions.render(r))

    def test_every_profile_and_origin(self):
        for profile in ("direct", "discovery", "exploration"):
            for source in ("bot", "author", "new_player"):
                p = document([span(1)])
                p["attempts"][0].update(source=source, profile=profile)
                p["source"] = "game"
                r = sessions.audit(p)
                self.assertEqual(r["source"], "game")
                self.assertEqual((r["runs"][0]["profile"], r["runs"][0]["source"]), (profile, source))

    def test_optional_replay_and_passive_excluded_from_progress(self):
        p = document([span(100, verb="activer"), span(300, "optional", verb="ouvrir", target="coffre"),
                      span(450, "replay", verb="ouvrir", target="sas"), span(500, "pause"),
                      span(530, "load"), span(600, "cinematic"), span(700, "wait"),
                      span(1000, verb="activer")], min_targets=2, min_main_ms=401, max_passive_pct=25)
        r = sessions.audit(p)
        self.assertEqual(codes(r), {"PLAY_SHORT", "FEW_TARGETS"})
        a = r["attempts"][0]
        self.assertEqual(a["passive_pct"], 25)
        self.assertEqual(a["longest_gap_ms"], 300)
        self.assertEqual(a["row"]["nonplay_s"], .25)
        self.assertEqual(a["row"]["replay_s"], .15)
        self.assertEqual(a["row"]["optional_s"], .2)
        self.assertEqual(a["row"]["main_s"], .4)
        self.assertEqual(a["distinct"], 1)
        p["targets"]["max_passive_pct"] = 24.9
        self.assertIn("PASSIVE", codes(sessions.audit(p)))

    def test_same_input_across_timestamps_and_state_changes(self):
        p = document([span(50, verb="Activer"), span(50, zone=" a ", verb=" activer ", effect="éteint"),
                      span(60, verb="ACTIVER", target="Panneau "), span(100, zone="B", verb="activer")])
        r = sessions.audit(p)
        self.assertEqual(codes(r), {"SAME_INPUT"})
        a = r["attempts"][0]
        self.assertEqual(a["distinct"], 2)
        self.assertEqual(a["chain"]["count"], 3)
        self.assertEqual((a["chain"]["start_ms"], a["chain"]["end_ms"]), (50, 60))

    def test_verb_or_target_change_breaks_repeat(self):
        p = document([span(0, verb="ouvrir"), span(1, verb="fermer"), span(2, verb="fermer", target="sas"),
                      span(3, verb="ouvrir")], max_same=1)
        r = sessions.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual(r["attempts"][0]["chain"]["count"], 1)

    def test_initial_and_final_action_gaps(self):
        for steps in ([span(35)], [span(35, verb="ouvrir")], [span(5, verb="ouvrir"), span(40)]):
            p = document(steps, max_gap_ms=35)
            a = sessions.audit(p)["attempts"][0]
            self.assertEqual(a["longest_gap_ms"], 35)
            p["targets"]["max_gap_ms"] = 34
            self.assertEqual(codes(sessions.audit(p)), {"INPUT_GAP"})

    def test_abandons_do_not_qualify_for_wins(self):
        p = document([span(8)], "abandoned", min_targets=2, min_main_ms=100)
        self.assertEqual(codes(sessions.audit(p)), {"UNFINISHED"})
        p["attempts"].append(dict(p["attempts"][0], id="2", outcome="completed"))
        r = sessions.audit(p)
        self.assertEqual(r["completed"], 1)
        self.assertEqual(codes(r), {"FEW_TARGETS", "PLAY_SHORT"})
        self.assertEqual([row["outcome"] for row in r["runs"]], ["abandoned", "completed"])

    def test_random_partitions_conserve_time(self):
        rng = random.Random(2261)
        for _ in range(120):
            labels = ["main", "optional", "replay", "wait", "load", "pause", "cinematic"]
            timeline, end, rows = [], 0, []
            for n in range(rng.randint(1, 25)):
                mode, dt = rng.choice(labels), rng.randint(1, 24)
                timeline.extend([mode]*dt)
                end += dt
                rows.append(span(end, mode, zone=str(n % 3)))
            r = sessions.audit(document(rows, "abandoned"))["attempts"][0]
            self.assertEqual(sum(r["times_ms"].values()), end)
            self.assertEqual(sum(r["areas_ms"].values()), timeline.count("main"))
            self.assertEqual(r["row"]["elapsed_s"], end/1000)
            for k in labels:
                self.assertEqual(r["times_ms"].get(k, 0), timeline.count(k))

    def test_profile_and_identifiers(self):
        for change in (dict(profile="direct"), dict(profile="unknown"), dict(source="game"),
                       dict(outcome=""), dict(id="A01")):
            p = sample()
            p["attempts"][1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                sessions.audit(p)

    def test_invalid_times_and_actions(self):
        for spans in ([], [span(1), span(0)], [span(True)], [span(1.0)], [span(1), span(1)],
                      [span(0, verb="ouvrir")], [span(1, "wait", verb="ouvrir")],
                      [span(1, "pause", verb="ouvrir")], [span(2, verb=" ")],
                      [span(1, zone="")], [span(4, "inconnu")], [span(1000000001)]):
            with self.subTest(spans=spans), self.assertRaises(ValueError):
                sessions.audit(document(spans))

    @unittest.skipUnless(shutil.which("node"), "Node absent")
    def test_recorder_to_python(self):
        script = """
import assert from "node:assert/strict";
const {beginAttempt} = await import(process.argv[1]);
const meta = {id:'M', profile:'discovery', source:'new_player', zone:'sas'};
let at = 3600;
const clock = () => at;
const session = beginAttempt(meta, clock);
assert.throws(() => beginAttempt({...meta, source:'game'},clock), TypeError);
assert.throws(() => beginAttempt(meta,()=>NaN), TypeError);
assert.throws(() => session.finish('completed'), RangeError);
at += 125.2;
session.accept('toucher', 'commande', 'validation');
session.accept('toucher', 'seconde', 'déverrouillage');
session.change('pause');
assert.throws(() => session.accept('toucher','clé','prise'), TypeError);
at += 250;
session.change('replay', 'hall');
at += 200;
session.change('main');
at -= .05;
assert.throws(() => session.change('wait'), RangeError);
at += .05;
at += 25.5;
session.accept('entrer','bureau','fin');
const result = session.finish('completed');
assert.throws(() => session.change('load'));
assert.throws(() => session.finish('completed'));
assert.deepEqual(result.spans.map(s => s.until_ms), [125,125,375,575,601]);
assert.equal(result.spans[4].zone, 'hall');
const late = beginAttempt(meta, clock);
at += 1e9+5;
assert.throws(() => late.finish('abandoned'), RangeError);
process.stdout.write(JSON.stringify(result));
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", script,
                               (SKILL/"scripts"/"session.mjs").as_uri()], capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        p = document([])
        p["attempts"] = [json.loads(proc.stdout)]
        r = sessions.audit(p)["attempts"][0]
        self.assertEqual(r["areas_ms"], {"sas": 125, "hall": 26})
        self.assertEqual([a["at_ms"] for a in r["actions"]], [125, 125, 151])
        self.assertEqual(r["row"]["replay_s"], .2)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "données.json"
            for limit, code in ((500, 0), (50, 1), (-5, 2)):
                p = document([span(100)], max_gap_ms=limit)
                data.write_text(json.dumps(p), encoding="utf-8-sig")
                cmd = [sys.executable, str(SKILL / "scripts" / "sessions.py"), str(data), "--json"]
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertEqual(json.loads(r.stdout), sessions.audit(p))
                else:
                    self.assertNotIn("Traceback", r.stderr)
