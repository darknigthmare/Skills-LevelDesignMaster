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


class ReviewTen(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "projet"
        shutil.copytree(SKILL / "assets", self.root)

    def revise(self, name, change):
        path = self.root / (name + ".json")
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def get(self):
        r = review.review(self.root / "review-ten.json")
        self.assertEqual(len(r["cases"]), 10)
        self.assertTrue(review.render(r))
        html = review_html.page(r, review.LABELS, review.ROUTES, review.describe)
        self.assertEqual(html.count('<section id='), 10)
        self.assertEqual(html.count("<circle "), 14)
        return r, html

    def test_examples(self):
        r, html = self.get()
        self.assertEqual(r["issues_count"], 0)
        for label in ("160.6 ms", "Pire reprise", "84.593 %", "0.5 s", "Chloé", "bâche jaune",
                      "Temps d’image", "Changements de posture", "Décision", "scierie"):
            self.assertIn(label, html)

    def test_each_example_can_report_a_failure(self):
        self.revise("pacing", lambda p: p["targets"].update(max_gap_s=151))
        self.revise("checkpoints", lambda p: p["saves"][2]["restored"].update(courant=1))
        self.revise("seeds", lambda p: p["runs"][1].update(outcome="blocked"))
        self.revise("openings", lambda p: p["goals"]["Réponse préparée"].update(min_pct=85))
        self.revise("jumps", lambda p: p.update(min_window_ms=170))
        self.revise("clearance", lambda p: p["sections"][1].update(headroom=.9))
        self.revise("staging", lambda p: p["slots"].pop("poste"))
        self.revise("spawns", lambda p: p["goals"]["prise du pont"].update(max_gap_s=.4))
        self.revise("extraction", lambda p: p["exits"]["treuil"].update(capacity=1))
        self.revise("logistics", lambda p: p["workshops"]["scierie"]["transport"].update(go_s=19))
        r, html = self.get()
        for row, code in zip(r["cases"], ("LULL", "SAVE_STATE", "SEED_BLOCKED", "DRAW", "TIMING",
                                         "HEADROOM", "NO_LAYOUT", "START_GAP", "SEAT_CONFLICT", "DEADLINE")):
            with self.subTest(case=row["id"]):
                self.assertEqual(row["status"], "review")
                self.assertIn(code, {i["code"] for i in row["issues"]})
                self.assertIn(code, html)
                self.assertTrue(row["first_check"])

    def test_inconsistent_totals(self):
        self.revise("pacing", lambda p: p["phases"][-1].update(passive_s=9))
        self.revise("checkpoints", lambda p: p.update(duration_s=1441))
        report, html = self.get()
        self.assertEqual(report["issues_count"], 2)
        self.assertEqual(html.count("ROUTE_MISMATCH"), 4)
        self.revise("pacing", lambda p: p.update(match_route="rush"))
        self.revise("checkpoints", lambda p: p.update(match_route="explore"))
        self.assertEqual(self.get()[0]["issues_count"], 2)

    def test_route_requires_plan(self):
        self.revise("review-ten", lambda p: p["cases"][0].pop("plan"))
        with self.assertRaisesRegex(ValueError, "match_route"):
            self.get()

    def test_html_escapes_text_and_reports_missing_checks(self):
        marker = "</title><script>1</script>"
        self.revise("pacing", lambda p: p["decisions"][2].update(verb=marker))
        self.revise("seeds", lambda p: p.update(profile=marker))
        self.revise("checkpoints", lambda p: [p["saves"][0].pop(k) for k in ("expected", "restored")])
        r, html = self.get()
        self.assertNotIn(marker, html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Reprises sans contrôle", html)
        self.assertEqual(r["issues_count"], 0)
