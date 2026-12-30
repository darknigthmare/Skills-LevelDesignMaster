import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import review
import review_html


class FieldReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "données"
        shutil.copytree(SKILL / "assets", self.root)

    def revise(self, name, change):
        path = self.root / (name + ".json")
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def get(self):
        result = review.review(self.root / "review-field.json")
        html = review_html.page(result, review.LABELS, review.ROUTES, review.describe)
        return result, html, review.render(result)

    def test_examples(self):
        r, html, text = self.get()
        self.assertEqual(len(r["cases"]), 9)
        self.assertEqual(sum(len(c["results"]) for c in r["cases"]), 10)
        self.assertEqual(r["issues_count"], 0)
        self.assertEqual(r["cases"][0]["results"]["benchmarks"]["band"]["ratio_pct"], 95.5)
        for word in ("<svg", "mobile", "fanion", "95.5", "Simulation"):
            self.assertIn(word, html)
        self.assertIn("382", text)

    def test_station_shortcut(self):
        self.revise("review-field", lambda d: d.update(
            cases=[dict(id="Station", sessions="sessions-short.json")]))
        r, html, text = self.get()
        c = r["cases"][0]
        self.assertEqual({i["code"] for i in c["issues"]}, {"PLAY_SHORT", "FEW_TARGETS", "SAME_INPUT"})
        self.assertIn("3 × poussoir", html)
        for value in ("0,8 s", "1,6 s", "cabine", "appuyer"):
            self.assertIn(value, html)
        self.assertIn("1.6 s", text)

    def test_all_ten_failures(self):
        self.revise("sessions", lambda d: d["targets"].update(max_gap_ms=500))
        self.revise("benchmarks", lambda d: d["targets"].update(min_ratio_pct=97))
        self.revise("objectives", lambda d: d["goals"][1].update(current="console"))
        self.revise("framing", lambda d: d["frames"]["mobile"]["layers"][1]["rect"].__setitem__(3, 300))
        self.revise("traffic", lambda d: d["actors"]["chariot"].update(start_ms=1000))
        self.revise("waves", lambda d: d.update(max_pressure=1))
        self.revise("shifts", lambda d: d["worlds"]["basse"]["links"][1].pop("needs"))
        self.revise("coop", lambda d: d["stages"][1]["window_ms"].__setitem__(1, 11499))
        self.revise("reach", lambda d: d["tasks"]["Lever le loquet"]["grips"]["loquet"]["path"][1].__setitem__(2, .62))
        self.revise("rhythm", lambda d: d["events"][0].update(hand="left"))
        r, html, text = self.get()
        expected = {"INPUT_GAP", "BENCH_SHORT", "GOAL_ZONE", "MASKED", "TRAFFIC_COLLISION",
                    "NO_WAVE_PLAN", "SHIFT_BYPASS", "COOP_BLOCK", "GESTURE_CHANGE", "RHYTHM_BUSY"}
        observed = {i["code"] for row in r["cases"] for i in row["issues"]}
        self.assertFalse(expected-observed, (expected-observed, observed))
        for row in r["cases"]:
            self.assertTrue(row["first_check"])
        for code in expected:
            self.assertIn(code, html)
            self.assertIn(code, text)
        self.assertEqual(r["cases"][1]["results"]["objectives"]["proposal"]["changes"][0]["new"], "écluse")
        self.assertEqual(r["cases"][2]["results"]["framing"]["proposal"]["move"], ["fanion"])

    def plan(self, mode="project", source="game"):
        self.revise("review-field", lambda d: d.update(mode=mode, cases=[
            dict(d["cases"][0], plan="after.json", min_discoveries=3)]))
        self.revise("sessions", lambda d: d.update(source=source))
        self.revise("benchmarks", lambda d: d.update(provenance=source))

    def test_sessions_supply_runs(self):
        self.plan()
        c = self.get()[0]["cases"][0]
        self.assertEqual(c["discoveries"], 3)
        self.assertEqual(c["results"]["runs"]["source"], "game")
        self.assertEqual(c["results"]["runs"]["build"], "canal-test-06")
        self.plan("example")
        self.assertEqual(self.get()[0]["cases"][0]["discoveries"], 0)
        self.plan(source="synthetic")
        c = self.get()[0]["cases"][0]
        self.assertEqual(c["discoveries"], 0)
        self.assertIn("SAMPLE", {i["code"] for i in c["issues"]})

    def test_inconsistent_durations(self):
        self.plan()
        for delta, count in ((.001, 3), (.002, 0)):
            self.revise("benchmarks", lambda d: d["candidate"]["runs"][0].update(
                nonplay_s=17+delta, elapsed_s=447+delta))
            c = self.get()[0]["cases"][0]
            self.assertEqual(c["discoveries"], count)
            if not count:
                self.assertIn("SESSION_MISMATCH", c["first_check"])
                self.assertIn("nonplay_s", str(c["issues"]))

    def test_explicit_run_id_conflict(self):
        self.plan()
        runs = self.get()[0]["cases"][0]["results"]["sessions"]["runs"]
        runs[0]["id"] = "Autre"
        (self.root / "explicit.json").write_text(json.dumps(runs), encoding="utf-8")
        self.revise("review-field", lambda d: d["cases"][0].update(
            runs=dict(file="explicit.json", build="canal-test-06", source="game")))
        c = self.get()[0]["cases"][0]
        self.assertEqual(c["discoveries"], 0)
        self.assertEqual(sum(i["code"] == "SESSION_MISMATCH" for i in c["issues"]), 2)

    def test_source_and_version(self):
        self.revise("sessions", lambda d: d.update(source="game"))
        with self.assertRaisesRegex(ValueError, "Provenance"):
            self.get()
        self.revise("sessions", lambda d: d.update(source="synthetic", build="différent"))
        with self.assertRaisesRegex(ValueError, "version"):
            self.get()

    def test_svg_escaping(self):
        marker = "</title><script>1</script>"
        self.revise("framing", lambda d: d["frames"]["mobile"]["layers"][0].update(id=marker))
        self.revise("framing", lambda d: d["frames"].update({marker: d["frames"].pop("mobile")}))
        html = self.get()[1]
        self.assertNotIn(marker, html)
        self.assertIn("&lt;script&gt;", html)
