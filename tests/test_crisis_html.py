import json
from pathlib import Path
import re
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import crisis
import crisis_html


def sample():
    return json.loads((SKILL / "assets/crisis.json").read_text(encoding="utf-8"))


def embedded(page):
    return json.loads(re.search(r'<script type="application/json" id="scenario">(.*?)</script>', page).group(1))


def fingerprint(page):
    return re.search(r'const version="([0-9a-f]{64})"', page).group(1)


class CrisisHTML(unittest.TestCase):
    def test_self_contained_scenario(self):
        r = crisis.audit(sample())
        page = crisis_html.page(r)
        self.assertNotRegex(page, r'<script[^>]+src=|<link\b|\bfetch\(|\bXMLHttpRequest\b|__SCENARIO_')
        for key in ("actions", "locations", "events", "graph", "endings", "name", "deadline_ms"):
            self.assertEqual(embedded(page)[key], r[key])
        self.assertIn('id="file"', page)
        self.assertIn('id="resume"', page)
        self.assertIn('id="export"', page)

    def test_replay_embedded_choices(self):
        r = crisis.audit(sample())
        graph = embedded(crisis_html.page(r))["graph"]
        for witness in [*r["outcomes"].values(), r["best_score"]]:
            node = graph[0]
            for action in witness["order"]:
                edge, = [e for e in node["choices"] if e["action"] == action]
                node = graph[edge["target"]]
            self.assertTrue(node["success"])
            self.assertEqual(node["points"], witness["points"])
            self.assertEqual(node["at_ms"], witness["at_ms"])
            self.assertEqual(node["choices"], [])

    def test_scenario_changes_invalidate_browser_save(self):
        r = crisis.audit(sample())
        page = crisis_html.page(r)
        self.assertEqual(page, crisis_html.page(r))
        other = crisis.audit(dict(sample(), deadline_ms=r["deadline_ms"] - 1))
        self.assertNotEqual(fingerprint(page), fingerprint(crisis_html.page(other)))

    def test_literal_labels(self):
        spec = sample()
        text = '</script><script>1</script>&"⛴\u2028__SCENARIO_VERSION__'
        spec["name"] = text
        spec["actions"]["traverser"]["label"] = text
        page = crisis_html.page(crisis.audit(spec))
        self.assertNotIn("<script>1", page)
        self.assertNotIn("innerHTML", page)
        self.assertEqual(embedded(page)["name"], text)
        self.assertEqual(embedded(page)["actions"]["traverser"]["label"], text)

    def test_dead_ends_are_available_for_diagnosis(self):
        spec = sample()
        del spec["actions"]["échelle"]
        r = crisis.audit(spec)
        nodes = embedded(crisis_html.page(r))["graph"]
        self.assertTrue(any(not n["choices"] and not n["success"] for n in nodes))

    def test_truncated_or_unknown_policy_not_playable(self):
        with self.assertRaises(ValueError):
            crisis_html.page(crisis.audit(dict(sample(), max_states=2)))
        with self.assertRaises(ValueError):
            crisis_html.page(dict(crisis.audit(sample()), policy="unknown"))


if __name__ == "__main__":
    unittest.main()
