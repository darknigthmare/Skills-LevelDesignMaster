import itertools
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import supplies


def load():
    return json.loads((SKILL / "assets" / "supplies.json").read_text(encoding="utf-8"))


def single(costs, slots, initial=0, cap=10, size=4):
    return {"name": "Essai", "resources": {"x": {"initial": initial, "capacity": cap, "per_pickup": size}},
            "stages": [{"name": str(i), "cost": {"x": c}, "slots": {"x": s}}
                       for i, (c, s) in enumerate(zip(costs, slots))]}


def codes(report):
    return [i["code"] for i in report["issues"]]


def main_resource(plan):
    return supplies.audit(plan)["routes"]["main"]["resources"]["x"]


class Supplies(unittest.TestCase):
    def test_example(self):
        plan = load()
        result = supplies.audit(plan)
        self.assertEqual(plan, load())
        self.assertEqual(codes(result), ["OPTIONAL_DEPENDENCY", "FRAGILE"])
        routes = result["routes"]
        self.assertEqual([routes[k]["minimum_extra"] for k in ("main", "rich", "poor")], [1, 0, 2])
        self.assertIsNone(routes["rich"]["first_break"])
        self.assertEqual(routes["poor"]["first_break"], plan["stages"][2]["name"])
        row = routes["main"]["resources"]["charges"]
        self.assertEqual([s["before"] for s in row["steps"]], [8, 8, 3])
        self.assertEqual(row["first_break"]["shortage"], 1)
        self.assertIsNone(row["first_break"]["after"])
        self.assertEqual(row["placements"], [{"stage": plan["stages"][1]["name"], "count": 1}])
        self.assertEqual(row["corrected_steps"][1]["overflow"], 2)
        self.assertEqual(row["corrected_steps"][-1]["before"], 10)

    def test_apply_poor_solution_once_protects_all_variants(self):
        plan = load()
        poor = supplies.audit(plan)["routes"]["poor"]
        stages = {s["name"]: s for s in plan["stages"]}
        for key, resource in poor["resources"].items():
            for placement in resource["placements"]:
                stage = stages[placement["stage"]]
                stage["pickups"][key] += placement["count"]
                stage["slots"][key] -= placement["count"]
        result = supplies.audit(plan)
        self.assertEqual(result["status"], "within_model")
        self.assertFalse(result["issues"])

    def test_capacity_cannot_be_bypassed_by_more_pickups(self):
        plan = single([11], [900], initial=2)
        self.assertEqual(codes(supplies.audit(plan)), ["SHORTAGE", "CAPACITY"])
        row = main_resource(plan)
        self.assertIsNone(row["minimum_extra"])
        self.assertEqual(row["placements"], [])
        self.assertEqual(row["blocked"]["before"], 10)

    def test_no_site_between_obstacles(self):
        plan = single([6, 6], [50, 0])
        self.assertIn("NO_PLACEMENT", codes(supplies.audit(plan)))
        row = main_resource(plan)
        self.assertEqual(row["first_break"]["stage"], "0")
        self.assertEqual(row["blocked"]["stage"], "1")
        self.assertIsNone(row["corrected_steps"])

    def test_size_and_latest_sites(self):
        row = main_resource(single([2, 6, 5], [4, 2, 0], initial=3, cap=12))
        self.assertEqual(row["placements"], [dict(stage="0", count=1), dict(stage="1", count=2)])
        self.assertEqual(row["minimum_extra"], 3)
        self.assertEqual([s["before"] for s in row["corrected_steps"]], [7, 12, 6])
        self.assertEqual(row["corrected_steps"][1]["overflow"], 1)

    def test_recovery_and_refill_limit_reserve(self):
        plan = single([3, 4, 7, 2], [0, 0, 0, 0], initial=8)
        plan["stages"][2]["refill"] = ["x"]
        plan["stages"][3]["recover"] = {"x": 9}
        row = main_resource(plan)
        self.assertEqual([s["tolerance"] for s in row["steps"]], [1, 1, 3, 8])
        self.assertEqual(row["steps"][3]["overflow"], 2)
        self.assertEqual(row["minimum_extra"], 0)

    def test_optional_pickup_cannot_rescue_earlier_obstacle(self):
        plan = single([2, 1], [0, 1])
        plan["stages"][1]["optional"] = {"x": 4}
        self.assertEqual(codes(supplies.audit(plan)), ["SHORTAGE", "NO_PLACEMENT"])

    def test_against_exhaustive_enumeration(self):
        rng = random.Random(938)
        for _ in range(300):
            cap, size = rng.randint(1, 8), rng.randint(1, 9)
            initial = rng.randint(0, cap)
            costs = [rng.randint(0, cap) for _ in range(4)]
            slots = [rng.randint(0, 2) for _ in costs]
            plan = single(costs, slots, initial, cap, size)
            for s in plan["stages"]:
                s["pickups"] = {"x": rng.randint(0, 1)}
                if rng.randrange(6) == 0:
                    s["refill"] = ["x"]
                else:
                    s["recover"] = {"x": rng.randint(0, 2)}

            def survives(extra, step=None, waste=0):
                stock = initial
                for i, s in enumerate(plan["stages"]):
                    if s.get("refill"):
                        stock = cap
                    stock += s.get("recover", {}).get("x", 0) + (s["pickups"]["x"] + extra[i]) * size
                    stock = min(cap, stock) - costs[i] - (waste if step == i else 0)
                    if stock < 0:
                        return False
                return True

            options = itertools.product(*(range(s + 1) for s in slots))
            optimum = min((sum(p) for p in options if survives(p)), default=None)
            result = main_resource(plan)
            self.assertEqual(result["minimum_extra"], optimum, plan)
            if optimum is not None:
                steps = result["corrected_steps"] or result["steps"]
                counts = [s["extra"] for s in steps]
                self.assertEqual(sum(counts), optimum)
                self.assertTrue(all(c <= n for c, n in zip(counts, slots)))
                for i, step in enumerate(steps):
                    self.assertTrue(survives(counts, i, step["tolerance"]))
                    self.assertFalse(survives(counts, i, step["tolerance"] + 1))

    def test_invalid_inputs(self):
        for args in ({"initial": 11}, {"capacity": 0}, {"per_pickup": 0}, {"initial": True},
                     {"capacity": 2.2}, {"per_pickup": -1}):
            plan = load()
            plan["resources"]["charges"].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                supplies.audit(plan)
        for args in ({"pickups": {"x": 1}}, {"missed": {"charges": 1}}, {"optional": []},
                     {"refill": ["x"]}, {"refill": ["charges", "charges"]}, {"other": 1},
                     {"refill": ["charges"], "recover": {"charges": 2}},
                     {"name": load()["stages"][1]["name"]}, {"cost": {"charges": True}}):
            plan = load()
            plan["stages"][0].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                supplies.audit(plan)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "supplies.json"
            for data, status in ((json.dumps(single([1], [0], initial=1)), 0),
                                 (json.dumps(load()), 1), ('{"x":0,"x":1}', 2)):
                path.write_text(data, encoding="utf-8-sig")
                cmd = [sys.executable, "scripts/supplies.py", str(path), "--json"]
                result = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, status, result.stderr)
                if status < 2:
                    self.assertEqual(json.loads(result.stdout), supplies.audit(json.loads(data)))
                else:
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
