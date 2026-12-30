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
import audit
import export_plan


class Production(unittest.TestCase):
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
        r = review.review(self.root / "review-production.json")
        text = review.render(r)
        html = review_html.page(r, review.LABELS, review.ROUTES, review.describe)
        self.assertEqual(html.count('<section id='), 7)
        self.assertEqual(sum(len(c["results"]) for c in r["cases"]), 10)
        self.assertIn("Agrandissement", text)
        self.assertIn("<polyline", html)
        self.assertIn("Capture simulée", html)
        return r, html

    def test_examples(self):
        r, html = self.get()
        self.assertEqual(r["issues_count"], 0)
        for label in ("720", "11 min 10 s", "Darse", "écluse", "550 ms", "630 Mio", "fournil", "éclaireur"):
            self.assertIn(label, html)

    def test_all_ten_failures(self):
        self.revise("extensions", lambda p: p.update(budget=5))
        self.revise("footprint", lambda p: p["targets"].update(max_local=1))
        self.revise("scene", lambda p: p["capture"]["entities"][-1].update(active=True))
        self.revise("campaign", lambda p: p.update(min_s=2300))
        self.revise("patrols", lambda p: p["route"][1].update(refuge_ms=0))
        self.revise("cover", lambda p: p.update(max_travel_ms=4500))
        self.revise("streaming", lambda p: p["zones"][2].update(lead_m=40))
        self.revise("gates", lambda p: p["samples"][2].__setitem__(2, 0))
        self.revise("parcels", lambda p: p["build"]["fournil"].update(at=[1, 1]))
        self.revise("cardturns", lambda p: p.update(hand={"outil": 2, "réponse": 1, "renfort": 2}))
        r, html = self.get()
        expected = {"EXTENSION_COST", "LOCAL_CLUSTER", "SCENE_COUNT", "CAMPAIGN_SHORT",
                    "PATROL_SYNC", "LONG_EXPOSURE", "STREAM_LATE", "SHORTCUT", "NO_EXTENSION", "NO_LEGAL_PLAY"}
        self.assertEqual({i["code"] for row in r["cases"] for i in row["issues"]}, expected)
        for row in r["cases"]:
            self.assertTrue(row["first_check"])
        for code in expected:
            self.assertIn(code, html)

    def test_no_extension_and_escaping(self):
        marker = "</title><script>1</script>"
        self.revise("footprint", lambda p: p["decisions"].update({marker: [1, 1]}))
        self.revise("extensions", lambda p: p.update(min_half_s=800))
        self.revise("scene", lambda p: p["capture"].update(build=marker))
        r, html = self.get()
        self.assertNotIn(marker, html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("NO_EXTENSION", html)

    def test_partial_reports_and_missing_data(self):
        self.revise("footprint", lambda p: p.update(path=[[0, 0], [1, 1]]))
        self.revise("review-production", lambda p: p["cases"][0].pop("link"))
        self.revise("campaign", lambda p: p["chapters"][0]["routes"][0].update(active_s=None))
        self.revise("cover", lambda p: p.update(max_travel_ms=1000))
        r, html = self.get()
        self.assertIn("COVER_TIME", html)
        self.assertIn("UNBUDGETED", html)

    def test_export_is_new_and_reusable(self):
        dest = self.root / "nouveau.json"
        source = self.root / "extensions.json"
        out = export_plan.export(source, dest)
        plan = review.read(dest)
        self.assertEqual(plan, out["proposal"]["plan"])
        self.assertEqual(audit.audit(plan)["status"], "within_model")
        self.assertEqual(out["proposal"]["after"]["main_s"], 670)
        with self.assertRaises(FileExistsError):
            export_plan.export(source, dest)
        with self.assertRaises(ValueError):
            export_plan.export(source, self.root / "nouveau.txt")
        self.assertEqual(plan, review.read(dest))

    def test_export_cli(self):
        dest = self.root / "essai.json"
        def call():
            return subprocess.run([sys.executable, str(SKILL / "scripts" / "export_plan.py"),
                                   str(self.root / "extensions.json"), str(dest)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode
        self.revise("extensions", lambda p: p.update(budget=0))
        self.assertEqual(call(), 1)
        self.assertFalse(dest.exists())
        self.revise("extensions", lambda p: p.update(budget=8))
        self.assertEqual(call(), 0)
        self.assertTrue(dest.exists())
        self.assertEqual(call(), 2)
