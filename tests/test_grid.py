import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import grid


def plan(*rows, **options):
    return {"name": "Test", "rows": list(rows), "body": [1, 1], "objectives": [], **options}


def codes(result):
    return {i["code"] for i in result["issues"]}


class Grid(unittest.TestCase):
    def test_pumps(self):
        result = grid.audit(json.loads((SKILL / "assets/grid.json").read_text(encoding="utf-8")))
        self.assertEqual(result["status"], "within_model")
        self.assertEqual(result["optimistic"]["steps"], 10)
        self.assertEqual(result["legal"]["steps"], 18)
        self.assertEqual(result["legal"]["collected"], ["a", "b"])
        self.assertEqual(result["fastest"], result["legal"])
        self.assertIsNone(result["bypass"])
        path = result["legal"]["path"]
        self.assertEqual([path[0], path[-1]], [[1, 1], [11, 1]])
        self.assertEqual(sum(abs(a-x) + abs(b-y) for (a, b), (x, y) in zip(path, path[1:])), 18)

    def test_shortcut(self):
        result = grid.audit(plan("S..E", ".a..", objectives=["a"], min_steps=6))
        self.assertEqual(codes(result), {"BYPASS", "SHORT"})
        self.assertEqual(result["fastest"]["steps"], 3)
        self.assertEqual(result["bypass"], result["fastest"])
        self.assertEqual(result["legal"]["steps"], 5)

    def test_bypass_even_when_longer(self):
        result = grid.audit(plan("SaE", "...", objectives=["a"]))
        self.assertEqual(codes(result), {"BYPASS"})
        self.assertEqual(result["bypass"]["steps"], 4)
        self.assertEqual(result["legal"]["steps"], 2)

    def test_exit_is_terminal_only_once_armed(self):
        source = plan("SEa", objectives=["a"])
        self.assertEqual(codes(grid.audit(source)), {"BYPASS", "NO_LEGAL_ROUTE", "UNREACHABLE"})
        result = grid.audit({**source, "exit_needs": ["a"]})
        self.assertFalse(result["issues"])
        self.assertEqual(result["legal"]["steps"], 3)

    def test_missing_switch_and_combined_locks(self):
        result = grid.audit(plan("SaAAbE", doors={"A": ["a", "b"]}, objectives=["b"]))
        self.assertEqual(codes(result), {"NO_EXIT", "UNREACHABLE"})
        self.assertEqual(result["unreachable"], ["b"])
        self.assertEqual(result["optimistic"]["steps"], 5)
        result = grid.audit(plan("SabAAE", doors={"A": ["a", "b"]}, objectives=["b"]))
        self.assertFalse(result["issues"])
        self.assertEqual(result["legal"]["collected"], ["a", "b"])

    def test_static_prop(self):
        result = grid.audit(plan("S.XE"))
        self.assertEqual(codes(result), {"NO_EXIT", "PROP_BLOCK"})
        self.assertIsNone(result["optimistic"])
        self.assertEqual(result["without_props"]["steps"], 3)

    def test_wide_body(self):
        source = plan("S..E", "..#.", body=[1, 2])
        result = grid.audit(source)
        self.assertEqual(codes(result), {"NO_EXIT", "NARROW"})
        self.assertEqual(result["smaller_body"]["steps"], 3)
        source["rows"][1] = "...."
        self.assertEqual(grid.audit(source)["legal"]["steps"], 3)

    def test_closed_door_under_body(self):
        result = grid.audit(plan("SaAE.", doors={"A": ["a"]}, body=[2, 1]))
        self.assertEqual(codes(result), {"NO_EXIT", "NARROW", "UNREACHABLE"})
        self.assertEqual(result["optimistic"]["steps"], 3)

    def test_spawn_and_exit_clearance(self):
        result = grid.audit(plan("S#..E", body=[2, 1]))
        self.assertEqual(codes(result), {"NO_EXIT", "SPAWN_BLOCKED", "EXIT_BLOCKED"})

    def test_no_diagonal(self):
        self.assertEqual(codes(grid.audit(plan("S#", "#E"))), {"NO_EXIT"})

    def test_optional_one_way_trap(self):
        result = grid.audit(plan("S..E", "#v##", "#.##"))
        self.assertEqual(codes(result), {"SOFTLOCK"})
        self.assertEqual(result["legal"]["steps"], 3)
        self.assertFalse(grid.audit(plan("S..E", "#^##", "#.##"))["issues"])

    def test_invalid_input(self):
        for bad in [None, plan("SE", "."), plan("SS"), plan("SaaE"), plan("S?E"),
                    plan("SAE"), plan("SaAE", doors={"A": []}), plan("SE", doors={"A": ["x"]}),
                    plan("SE", body=[0, 3]), plan("SE", body=[True, 1]), plan("SE", min_steps=False),
                    plan("SE", objectives=["x"]), plan("SaE", objectives=["a", "a"]),
                    plan("SaE", exit_needs=["q"]), plan("SE", unknown=True)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                grid.audit(bad)

    def test_state_limit(self):
        with patch.object(grid, "LIMIT", 4), self.assertRaisesRegex(ValueError, "états"):
            grid.audit(plan("SabE"))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            for data, code in [(json.dumps(plan("SE")), 0), (json.dumps(plan("S#E")), 1),
                               ('{"rows":[],"rows":[]}', 2), ('{', 2)]:
                path.write_text(data, encoding="utf-8-sig")
                run = subprocess.run([sys.executable, str(SKILL / "scripts/grid.py"), str(path), "--json"],
                                     capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code == 2:
                    self.assertIn("Plan invalide", run.stderr)
                else:
                    self.assertEqual(json.loads(run.stdout)["status"], "review" if code else "within_model")


if __name__ == "__main__":
    unittest.main()
