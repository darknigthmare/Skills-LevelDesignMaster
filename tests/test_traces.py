import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import traces


def node(at, place):
    return {"at_s": at, "type": "node", "node": place}


def save(at, slot="1"):
    return {"at_s": at, "type": "save", "slot": slot}


def reload_at(at, place, marks, slot="1"):
    return {"at_s": at, "type": "reload", "slot": slot, "node": place, "milestones": marks}


def codes(result):
    return {i["code"] for i in result["issues"]}


class Traces(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((SKILL / "assets/after.json").read_text(encoding="utf-8"))
        self.sample = json.loads((SKILL / "assets/traces.json").read_text(encoding="utf-8"))
        self.events = self.sample["runs"][0]["events"]

    def analyze(self, *events):
        if events:
            self.events[:] = events
        return traces.analyze(self.plan, self.sample)

    def test_published_example(self):
        result = self.analyze()
        self.assertEqual(result["source"], "synthetic")
        self.assertEqual(result["status"], "within_model")
        self.assertEqual(result["verified"], 1)
        self.assertEqual(result["rush_s"], 595)
        run = result["runs"][0]
        self.assertTrue(run["reloads"][0]["matches_save"])
        self.assertEqual([run[k] for k in ("elapsed_s", "pause_s", "active_s", "progress_s", "replay_s")],
                         [1853, 28, 1825, 1440, 385])
        self.assertEqual([s["retained"] for s in run["segments"][:4]], [True, False, False, True])
        self.assertEqual(run["segments"][-1]["active_s"], 85)

    def test_direct_unknown_transition_never_verified(self):
        result = self.analyze(node(0, "quai"), node(50, "bac"))
        self.assertEqual(codes(result), {"UNKNOWN_EDGE", "MISSED_OBJECTIVE", "FAST_RUN", "RUSH"})
        self.assertEqual((result["completed"], result["verified"]), (1, 0))
        self.assertIsNone(result["runs"][0]["segments"][0]["rush_s"])

    def test_missing_objective_without_unknown_edge(self):
        self.plan["edges"].append({"from": "quai", "to": "bac", "distance": 6000})
        result = self.analyze(node(0, "quai"), node(1000, "bac"))
        self.assertEqual(codes(result), {"MISSED_OBJECTIVE"})
        self.assertEqual(result["runs"][0]["missing_objectives"], ["courant", "radio", "vanne"])

    def test_unmapped_node_does_not_merge_neighbours(self):
        self.events.insert(1, node(3, "raccourci"))
        result = self.analyze()
        self.assertEqual(codes(result), {"UNKNOWN_NODE", "UNKNOWN_EDGE"})
        self.assertEqual(len(result["issues"]), 3)
        self.assertFalse(result["runs"][0]["verified"])

    def test_pause_cannot_hide_fast_segment(self):
        self.events[1:1] = [{"at_s": 2, "type": "pause"}, {"at_s": 82, "type": "resume"}]
        result = self.analyze()
        self.assertEqual(codes(result), {"FAST_EDGE"})
        self.assertEqual(result["runs"][0]["segments"][0]["active_s"], 15)

    def test_incomplete(self):
        result = self.analyze(node(0, "quai"), node(120, "vigie"))
        self.assertEqual(codes(result), {"UNFINISHED"})
        self.assertEqual((result["completed"], result["verified"]), (0, 0))

    def test_reset_erases_lost_objective(self):
        self.events[8:10] = []
        result = self.analyze()
        self.assertEqual(codes(result), {"UNKNOWN_EDGE", "MISSING_NEEDS", "MISSED_OBJECTIVE"})
        self.assertEqual(result["runs"][0]["missing_objectives"], ["courant"])

    def test_missing_save_is_unknown(self):
        self.events.pop(2)
        result = self.analyze()
        self.assertEqual(codes(result), {"UNKNOWN_SAVE"})
        run = result["runs"][0]
        self.assertIsNone(run["progress_s"])
        self.assertIsNone(run["replay_s"])
        self.assertFalse(run["verified"])
        self.assertTrue(all(s["retained"] is None for s in run["segments"]))

    def test_wrong_restored_flags(self):
        self.events[7]["milestones"] = ["courant"]
        result = self.analyze()
        self.assertEqual(codes(result), {"RESTORE"})
        self.assertFalse(result["runs"][0]["reloads"][0]["matches_save"])

    def test_lost_prerequisite_is_not_forgiven(self):
        self.events[5:10] = [save(475), reload_at(880, "courant", [])]
        self.assertEqual(codes(self.analyze()), {"RESTORE", "MISSING_NEEDS", "MISSED_OBJECTIVE"})

    def test_repeated_reload_and_overwrite(self):
        result = self.analyze(node(0, "quai"), save(0), node(95, "vigie"), save(95),
                              node(195, "rive"), reload_at(200, "vigie", []),
                              node(350, "toit"), reload_at(350, "vigie", []), node(440, "rive"))
        self.assertEqual(codes(result), {"UNFINISHED"})
        run = result["runs"][0]
        self.assertEqual(run["progress_s"], 185)
        self.assertEqual(run["replay_s"], 255)

    def test_mixed_runs_and_game_source(self):
        second = {"id": "second", "events": [node(0, "quai"), node(400, "bac")]}
        self.sample.update(source="game")
        self.sample["runs"].append(second)
        result = self.analyze()
        self.assertEqual(result["source"], "game")
        self.assertEqual((result["completed"], result["verified"]), (2, 1))
        self.assertEqual(result["status"], "review")

    def test_invalid_sequences(self):
        for event in [node(-1, "vigie"), node(96, "vigie"), node(True, "vigie"), node(float("inf"), "vigie"),
                      {"type": "resume", "at_s": 1}, {"type": "pause", "at_s": 0},
                      {"type": "other", "at_s": 0}, save(2, ""), reload_at(2, "vigie", ["a", "a"]),
                      {"at_s": 1, "type": "node"}, {"type": "node", "at_s": 3, "node": "vigie", "extra": 0}]:
            data = deepcopy(self.sample)
            data["runs"][0]["events"].insert(1, event)
            with self.subTest(event=event), self.assertRaises(ValueError):
                traces.analyze(self.plan, data)

    def test_invalid_structure(self):
        for bad in [{"runs": []}, {"plan": "autre"}, {"source": ""}, {"build": ""},
                    {"runs": self.sample["runs"] * 2}, {"runs": [{"id": "x", "events": []}]},
                    {"runs": [{"id": "x", "events": [node(1, "quai")]}]},
                    {"runs": [{"id": "x", "events": self.events + [node(1900, "quai")]}]}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                traces.analyze(self.plan, {**self.sample, **bad})

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "traces.json"
            unfinished = {"id": "court", "events": [node(0, "quai")]}
            for data, code in [(json.dumps(self.sample), 0),
                               (json.dumps({**self.sample, "runs": [unfinished]}), 1),
                               ('{"runs":[],"runs":[]}', 2)]:
                path.write_text(data, encoding="utf-8-sig")
                run = subprocess.run([sys.executable, str(SKILL / "scripts/traces.py"),
                                      str(SKILL / "assets/after.json"), str(path), "--json"],
                                     capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code == 2:
                    self.assertIn("Entrée invalide", run.stderr)
                else:
                    self.assertEqual(json.loads(run.stdout)["status"], "review" if code else "within_model")


if __name__ == "__main__":
    unittest.main()
