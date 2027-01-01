"""Vérification des journaux de navigation et de leur conversion en parties."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL/"scripts"))
import logbook
import sessions
import voyage

MANIFEST = SKILL/"assets/voyage.json"


def robots(course):
    program = """const fs = require("node:fs");
const course = JSON.parse(fs.readFileSync(0,"utf8"));
const source = fs.readFileSync(process.argv[1],"utf8");
const Sea = Function(source+";return Sea")();
const attempts = [];
for (const f of course.formats) {
  for (const quick of [false,true]) {
    const profile = quick ? "direct" : "discovery";
    attempts.push({id:profile+f.minutes, profile, minutes:f.minutes, source:"bot",
                   outcome:"completed", log:Sea.auto(course,f,quick)});
  }
}
process.stdout.write(JSON.stringify(attempts));"""
    result = subprocess.run(["node","-e",program,str(SKILL/"scripts/voyage_engine.js")],
                            input=json.dumps(course),capture_output=True,encoding="utf-8",check=True)
    return json.loads(result.stdout)


def journal(course, *attempts):
    return dict(name=course["name"],build=course["build"],version=course["version"],attempts=list(attempts))


class Logbook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.course = voyage.assemble(MANIFEST)["course"]
        cls.fmt = cls.course["formats"][0]

    def entry(self, key, variant="main"):
        t = self.course["water"][key][variant]
        return dict(id=key,variant=variant,move_ms=round(t["length"]*1000/self.course["speed"]),
                    work_ms=t["planned_s"]*1000,other_ms=0,turns=4,impacts=0,resets=0,hints=0,hull=4,
                    contacts=sum(row["kind"] == "goal" for row in t["rows"]))

    def author(self, **kw):
        base = dict(id="test",minutes=self.fmt["minutes"],profile="discovery",source="author",
                    outcome="completed",log=[self.entry(k) for k in self.fmt["ids"]])
        return dict(base,**kw)

    def analyze(self, *attempts):
        return logbook.audit(self.course,journal(self.course,*attempts))

    def test_synthetic_fixture_at_reference_time(self):
        r = self.analyze(self.author())
        self.assertFalse(r["issues"])
        self.assertEqual(r["attempts"][0]["main_ms"],self.fmt["active_s"]*1000)
        self.assertEqual(r["attempts"][0]["main_deficit_ms"],0)
        self.assertEqual(r["new_player_discoveries"],0)
        self.assertEqual(sessions.audit(r["sessions"][0])["completed"],1)
        self.assertEqual(r,json.loads(json.dumps(r,allow_nan=False)))

    def test_one_ms_short_does_not_count_detour_or_idle(self):
        attempt = self.author()
        entry = attempt["log"][0]
        loss = (self.fmt["active_s"]-self.fmt["min_main_s"])*1000+1
        entry["work_ms"] -= loss
        entry["other_ms"] = 2*loss
        reward = self.fmt["rewards"][0]
        attempt["log"].insert(1,self.entry(reward["at"],"side:"+reward["id"]))
        r = self.analyze(attempt)
        self.assertEqual([i["code"] for i in r["issues"]],["LOG_MAIN_SHORT"])
        row = r["attempts"][0]
        self.assertEqual(row["main_deficit_ms"],1)
        self.assertEqual(row["sectors"][0]["work_gap_ms"],loss)
        self.assertIsNone(row["sectors"][1]["main_gap_ms"])
        self.assertGreater(row["optional_ms"],0)
        exported = sessions.audit(r["sessions"][0])["attempts"][0]["times_ms"]
        self.assertEqual(exported,dict(main=row["main_ms"],optional=row["optional_ms"],wait=2*loss))
        self.assertIn(entry["id"],logbook.render(r))

    def test_fast_floor_all_profiles_and_no_false_newcomers(self):
        attempts = []
        for profile in ("direct","discovery","exploration"):
            a = self.author(id=profile,profile=profile,source="new_player")
            for step in a["log"]:
                track = self.course["water"][step["id"]][step["variant"]]
                step.update(move_ms=round(track["length"]*1000/self.course["fast"]),
                            work_ms=1,other_ms=500000)
            attempts.append(a)
        r = self.analyze(*attempts)
        self.assertEqual(sum(i["code"]=="LOG_FAST_SHORT" for i in r["issues"]),3)
        self.assertEqual(sum(i["code"]=="LOG_MAIN_SHORT" for i in r["issues"]),1)
        self.assertEqual(r["new_player_discoveries"],1)
        self.assertEqual(len(r["sessions"]),3)

    def test_only_earned_shortcuts(self):
        schedule = [self.entry(*p) for p in self.fmt["schedule"]]
        self.assertTrue(any(r["variant"]=="unlock" for r in schedule))
        self.analyze(self.author(log=schedule))
        i = next(i for i,r in enumerate(schedule) if r["variant"].startswith("side:"))
        for bad in (schedule[:i]+schedule[i+1:],schedule[:i]+schedule[i-1:],
                    schedule[:i]+[schedule[i]]+schedule[i:],
                    [schedule[i]]+schedule[:i]+schedule[i+1:]):
            with self.subTest(order=[s["variant"] for s in bad]),self.assertRaises(ValueError):
                self.analyze(self.author(log=bad))

    def test_partial_runs_and_empty_log(self):
        partial = self.author(outcome="abandoned",source="new_player")
        partial["log"].pop()
        empty = dict(partial,id="absent",log=[])
        r = self.analyze(partial,empty)
        self.assertEqual([i["code"] for i in r["issues"]],["LOG_UNFINISHED"])
        self.assertEqual(len(r["sessions"][0]["attempts"]),1)
        self.assertEqual(r["groups"][0]["abandoned"],2)
        self.assertIsNone(r["groups"][0]["median_main_ms"])
        self.assertEqual(r["new_player_discoveries"],0)
        self.assertIsNone(r["attempts"][0]["fast_deficit_ms"])
        with self.assertRaises(ValueError):
            self.analyze(dict(partial,outcome="completed"))
        with self.assertRaises(ValueError):
            self.analyze(self.author(outcome="abandoned"))

    def test_reject_mixed_builds_and_malformed_inputs(self):
        valid = self.author()
        report = journal(self.course,valid)
        for change in (dict(version="ancien"),dict(name="ailleurs"),dict(build="ancien"),
                       dict(attempts=[]),dict(attempts=[valid,valid])):
            with self.subTest(keys=tuple(change)),self.assertRaises(ValueError):
                logbook.audit(self.course,dict(report,**change))
        for change in (dict(source="?"),dict(profile="sprint"),dict(minutes=True),dict(minutes=999),
                       dict(id=" "),dict(outcome="perdu"),dict(log=None)):
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.analyze(self.author(**change))

    def test_reject_impossible_rows(self):
        for change in (dict(move_ms=1),dict(move_ms=10**8),dict(work_ms=0),dict(work_ms=True),
                       dict(other_ms=-1),dict(turns=0),dict(hull=0),dict(hull=5),dict(hints=None),
                       dict(contacts=0),dict(contacts=999),dict(impacts=999),dict(resets=999),
                       dict(variant="unlock"),dict(variant="intrus"),dict(id="inconnu")):
            attempt = self.author()
            attempt["log"][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.analyze(attempt)

    def test_persistent_hull_and_towing_distance(self):
        prefix = self.author()["log"][:2]
        prefix[0].update(impacts=3,hull=1)
        attempt = self.author(log=prefix,outcome="abandoned")
        # La deuxième section n'offre pas de réparation gratuite.
        with self.assertRaises(ValueError):
            self.analyze(attempt)
        track = self.course["water"][prefix[1]["id"]]["main"]
        extra = track["length"]/(len(track["rows"])-1)
        prefix[1].update(impacts=1,hull=3,resets=1,
                         move_ms=round((track["length"]+extra)*1000/self.course["fast"]))
        self.assertEqual(self.analyze(attempt)["issues"][0]["code"],"LOG_UNFINISHED")
        prefix[1]["move_ms"] -= 10
        with self.assertRaises(ValueError):
            self.analyze(attempt)

    @unittest.skipUnless(shutil.which("node"), "Node absent")
    def test_real_engine_exports(self):
        attempts = robots(self.course)
        r = self.analyze(*attempts)
        self.assertEqual(r["new_player_discoveries"],0)
        self.assertEqual(len(r["sessions"]),len(self.course["formats"])*2)
        for packet in r["sessions"]:
            self.assertEqual(packet["source"],"synthetic")
            self.assertEqual(sessions.audit(packet)["completed"],1)
        self.assertTrue(all(a["fast_deficit_ms"] for a in r["attempts"] if a["profile"]=="direct"))
        self.assertTrue(all(a["main_deficit_ms"] for a in r["attempts"] if a["profile"]=="discovery"))
        self.assertIn("robots",logbook.render(r))
        for field in ("work_ms","other_ms","move_ms","hints"):
            a = attempts[0]
            a["log"][0][field] += 10
            with self.subTest(field=field),self.assertRaises(ValueError):
                self.analyze(a)
            a["log"][0][field] -= 10
        with self.assertRaises(ValueError):
            self.analyze(dict(attempts[1],profile="discovery"))

    def test_cli_exports_exclusively(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, target = Path(tmp)/"journal.json",Path(tmp)/"lots"
            src.write_text(json.dumps(journal(self.course,self.author(log=[],outcome="abandoned"),
                                             self.author(id="partie"))),encoding="utf-8")
            cmd = [sys.executable,str(SKILL/"scripts/logbook.py"),str(MANIFEST),str(src),
                   "--sessions-dir",str(target),"--json"]
            first = subprocess.run(cmd,capture_output=True,encoding="utf-8")
            self.assertEqual(first.returncode,0,first.stderr)
            packet = json.loads((target/"sessions-001.json").read_text(encoding="utf-8"))
            self.assertEqual(packet,json.loads(first.stdout)["sessions"][0])
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            src.write_text(json.dumps(journal(self.course,self.author(log=[],outcome="abandoned"))),
                           encoding="utf-8")
            self.assertEqual(subprocess.run(cmd[:4],capture_output=True).returncode,1)
