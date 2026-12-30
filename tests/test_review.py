import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import review
import review_html


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "données avec espaces"
        shutil.copytree(SKILL / "assets", self.root)
        self.case = dict(id="port", plan="after.json")

    def get(self, name):
        return json.loads((self.root / (name + ".json")).read_text(encoding="utf-8"))

    def put(self, name, obj):
        path = self.root / (name + ".json")
        path.write_text(json.dumps(obj), encoding="utf-8-sig")
        return path

    def report(self, mode="project", second=None):
        cases = [self.case] if second is None else [self.case, second]
        return review.review(self.put("batch", dict(name="Lot", mode=mode, cases=cases)))

    def codes(self, **kw):
        return {issue["code"] for issue in self.report(**kw)["cases"][0]["issues"]}

    def test_examples(self):
        data = review.review(self.root / "review.json")
        self.assertEqual(len(data["cases"]), 9)
        self.assertIn("sightlines", data["cases"][0]["results"])
        self.assertEqual(data["cases"][-2]["results"]["world"]["coverage_pct"], 100)
        self.assertEqual(data["cases"][-1]["results"]["supplies"]["routes"]["poor"]["minimum_extra"], 0)
        self.assertEqual(data["cases"][1]["results"]["scope"]["minimum"]["distance"], 3684)
        self.assertEqual(data["issues_count"], 0)
        first = data["cases"][0]
        self.assertEqual(first["matched_runs"], 1)
        self.assertEqual(first["discoveries"], 0)
        changes = first["results"]["comparison"]
        self.assertIn("BYPASS", changes["resolved_codes"])
        self.assertEqual(changes["delta"]["main"]["active_s"], 1260)
        self.assertEqual(changes["delta"]["rush"]["active_s"], 585)
        self.assertTrue(first["notes"])
        self.assertEqual(data["status"], "within_model")

    def test_failure_does_not_mask_next_case(self):
        data = review.review(self.root / "review-failure.json")
        port, city, stock = data["cases"]
        self.assertEqual({i["code"] for i in stock["issues"]}, {"SPARSE", "FRAGILE", "OPTIONAL_DEPENDENCY"})
        self.assertEqual(data["status"], "review")
        self.assertTrue({"LOST_ROUTE", "TIME_DROP", "BYPASS"} <= {i["code"] for i in port["issues"]})
        self.assertFalse(city["results"]["economy"]["issues"])
        self.assertEqual(city["issues"][0]["code"], "TRAP")
        self.assertTrue(city["first_check"].startswith("TRAP"))
        self.assertTrue(port["first_check"].startswith("BYPASS"))
        self.assertIn("construire_maison", review_html.page(data, review.LABELS, review.ROUTES, review.describe))

    def test_incompatible_scope(self):
        self.case["scope"] = "scope.json"
        with self.assertRaisesRegex(ValueError, "Dimensions"):
            self.report()

    def test_compare_does_not_relax_targets(self):
        self.case.update(before="old.json")
        for change in ({"unit": "tile"}, {"targets": self.get("vr")["targets"]}):
            self.put("old", dict(self.get("after"), **change))
            with self.assertRaisesRegex(ValueError, "cibles"):
                self.report()

    def test_detect_shortening_even_if_still_within_targets(self):
        new = self.get("after")
        new["edges"][1]["play_s"] -= 50
        self.put("shorter", new)
        self.case.update(plan="shorter.json", before="after.json", max_drop_pct=2)
        self.assertEqual(self.codes(), {"TIME_DROP"})
        self.case["max_drop_pct"] = 4
        self.assertEqual(self.codes(), set())

    def test_invalid_baseline_does_not_hide_improved_current(self):
        old = self.get("after")
        old["edges"][0]["needs"] = ["vigie"]
        self.put("old", old)
        self.case.update(before="old.json")
        row = self.report()["cases"][0]
        self.assertFalse(row["issues"])
        self.assertIn("NO_EXIT", row["results"]["comparison"]["resolved_codes"])

    def test_human_evidence(self):
        self.case.update(min_discoveries=1)
        self.assertIn("SAMPLE", self.codes())
        self.case["runs"] = dict(file="runs.json", source="game", build="test")
        self.assertIn("SAMPLE", self.codes())
        runs = self.get("runs")
        runs[0]["source"] = "new_player"
        self.put("runs", runs)
        self.assertNotIn("SAMPLE", self.codes())
        self.assertIn("SAMPLE", self.codes(mode="example"))
        self.case["runs"]["source"] = "synthetic"
        self.assertIn("SAMPLE", self.codes())

    def test_separate_builds_or_sources(self):
        self.case = self.get("review")["cases"][0]
        self.case["runs"]["build"] = "autre"
        with self.assertRaises(ValueError):
            self.report()
        self.case["runs"].update(build=self.get("traces")["build"], source="game")
        with self.assertRaises(ValueError):
            self.report()

    def test_reconcile_clock_categories(self):
        self.case = self.get("review")["cases"][0]
        runs = self.get("runs")
        runs[-1].update(nonplay_s=29, replay_s=384)
        self.put("runs", runs)
        self.assertEqual(self.codes(), {"RUN_MISMATCH"})
        runs[-1].update(nonplay_s=28, replay_s=385, main_s=1300, optional_s=140)
        self.put("runs", runs)
        self.assertFalse(self.codes())
        runs[-1]["outcome"] = "abandoned"
        self.put("runs", runs)
        self.assertIn("RUN_MISMATCH", self.codes())

    def test_distinct_sessions_are_not_matched(self):
        self.case = self.get("review")["cases"][0]
        self.put("runs", self.get("runs")[:-1])
        row = self.report()["cases"][0]
        self.assertEqual(row["matched_runs"], 0)
        self.assertTrue(any("identifiant" in note for note in row["notes"]))

    def test_no_unknown_or_empty_case(self):
        for case in ({"id": "vide"}, {"id": "a", "traces": "traces.json", "grid": "grid.json"},
                     dict(self.case, spelling=True), dict(self.case, min_discoveries=False),
                     dict(self.case, max_drop_pct=5), dict(self.case, max_drop_pct=101, before="before.json")):
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.report(second=dict(case, id="autre"))
        with self.assertRaises(ValueError):
            self.report(second=dict(self.case, id=" PORT "))

    def test_duplicate_keys(self):
        for name in ("after", "batch"):
            path = self.put("batch", dict(name="test", mode="project", cases=[self.case]))
            (self.root / (name + ".json")).write_text('{"name":0,"name":1}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "répétée"):
                review.review(path)
            shutil.copyfile(SKILL / "assets" / "after.json", self.root / "after.json")

    def test_no_external_file(self):
        for bad in ("../escape.json", "brief.md", str(self.root / "after.json"),
                    "C:outside.json", "https://example.org/a.json", "after.json:data.json"):
            self.case["plan"] = bad
            with self.subTest(path=bad), self.assertRaises(ValueError):
                self.report()

    def test_escaped_labels(self):
        self.case["id"] = "<script>alert(1)</script>"
        self.case["grid"] = "grid.json"
        plan = self.get("after")
        plan["name"] = "<iframe>"
        self.put("after", plan)
        out = review_html.page(self.report(), review.LABELS, review.ROUTES, review.describe)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn("<svg", out)
        self.assertIn("&lt;iframe&gt;", out)
        self.assertNotIn("<script", out)
        self.assertNotIn("<iframe", out)

    def test_cli_and_protection(self):
        output = self.root / "nouveau.html"
        for name, target, code in (("review", output, 0), ("review-failure", self.root / "fail.html", 1),
                                    ("review", output, 2), ("review", self.root / "runs.json", 2),
                                    ("runs", self.root / "absent.html", 2)):
            cmd = [sys.executable, str(SKILL / "scripts" / "review.py"), name + ".json",
                   "--json", "--html", str(target)]
            p = subprocess.run(cmd, cwd=self.root, capture_output=True, encoding="utf-8")
            self.assertEqual(p.returncode, code, p.stderr)
            if code != 2:
                self.assertEqual(json.loads(p.stdout)["issues_count"] > 0, bool(code))
                self.assertIn("<!doctype html>", target.read_text(encoding="utf-8"))
            self.assertNotIn("Traceback", p.stderr)
        self.assertFalse((self.root / "absent.html").exists())

    def test_partial_choice_search_does_not_pass(self):
        limited = self.get("choices")
        limited["max_states"] = 1
        self.put("limited", limited)
        self.case = dict(id="cartes", choices="limited.json")
        self.assertIn("SEARCH_LIMIT", self.codes())
        html = review_html.page(self.report(), review.LABELS, review.ROUTES, review.describe)
        self.assertIn("Recherche incomplète", html)
        self.assertNotIn("Victoire garantie", html)

    def test_numeric_extremes_on_racing_inputs(self):
        plan = self.get("racing")
        plan["sectors"][0]["speed_cap"] = 1e-250
        self.put("racing", plan)
        self.case = dict(id="piste", racing="racing.json")
        with self.assertRaises(ValueError):
            self.report()

    def test_sizing_conflict_still_generates_html(self):
        plan = self.get("scope")
        for phase in plan["phases"]:
            phase["rush_fraction"] = 0
        self.put("scope", plan)
        self.case = dict(id="dimensionnement", scope="scope.json")
        self.assertIn("RUSH_SHORT", self.codes())
        html = review_html.page(self.report(), review.LABELS, review.ROUTES, review.describe)
        self.assertIn("Aucune fourchette", html)

    def test_reference_links(self):
        import re
        for file in (SKILL / "references").glob("*.md"):
            for path in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf-8")):
                if not path.startswith(("https://", "#")):
                    self.assertTrue((file.parent / path.split("#")[0]).exists(), (file, path))


if __name__ == "__main__":
    unittest.main()
