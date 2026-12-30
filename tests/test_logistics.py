from copy import deepcopy
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import logistics


def fixture():
    return json.loads((SKILL / "assets/logistics.json").read_text(encoding="utf-8"))


def line():
    return dict(name="Four", horizon_s=30, goal=dict(workshop="four", amount=2, by_s=12),
                workshops={"four": dict(machines=1, cycle_s=4, batch=1, store=2,
                                        transport=dict(fleet=1, payload=1, go_s=3, back_s=2))})


def codes(plan):
    return {i["code"] for i in logistics.audit(plan)["issues"]}


class Logistics(unittest.TestCase):
    def test_example(self):
        plan = fixture()
        saved = deepcopy(plan)
        result = logistics.audit(plan)
        self.assertEqual(plan, saved)
        self.assertEqual(result["status"], "within_model")
        self.assertEqual((result["first_s"], result["goal_s"], result["by_due"]), (27, 87, 8))
        self.assertEqual(result["ceiling_per_min"], 5)
        self.assertEqual(result["limiting"], ["scierie • transport"])
        self.assertEqual(result["delivered"], 13)

    def test_transport_bound(self):
        p = fixture()
        t = p["workshops"]["scierie"]["transport"]
        t["go_s"] = 19
        r = logistics.audit(p)
        self.assertEqual((r["first_s"], r["goal_s"], r["by_due"]), (39, 159, 4))
        self.assertEqual(r["ceiling_per_min"], 2.5)
        self.assertEqual(codes(p), {"RATE_CEILING", "LATE_FIRST", "DEADLINE"})
        t["fleet"] = 2
        self.assertEqual(logistics.audit(p)["goal_s"], 97)
        self.assertEqual(logistics.audit(p)["by_due"], 7)
        self.assertEqual(codes(p), {"LATE_FIRST"})

    def test_endpoints_inclusive(self):
        p = line()
        p["horizon_s"] = 12
        self.assertEqual(logistics.audit(p)["goal_s"], 12)
        self.assertFalse(codes(p))
        p["goal"]["by_s"] = 11
        self.assertEqual(codes(p), {"DEADLINE"})
        p["horizon_s"] = p["goal"]["by_s"] = 6
        self.assertEqual(codes(p), {"NO_DELIVERY", "DEADLINE"})

    def test_ready_stock_at_zero_and_fleet_turnaround(self):
        p = line()
        p["workshops"]["four"].update(initial=2)
        r = logistics.audit(p)
        self.assertEqual((r["first_s"], r["goal_s"]), (3, 8))
        p["workshops"]["four"]["transport"]["back_s"] = 0
        self.assertEqual(logistics.audit(p)["goal_s"], 6)

    def test_order_can_be_met_from_stock_despite_rate_gap(self):
        p = line()
        p["workshops"]["four"].update(initial=2, cycle_s=60)
        p["goal"]["min_per_min"] = 2
        self.assertEqual(codes(p), {"RATE_CEILING"})
        self.assertEqual(logistics.audit(p)["by_due"], 2)

    def test_full_lot_and_buffer(self):
        p = fixture()
        p["workshops"]["scierie"]["store"] = 1
        self.assertIn("STORE", codes(p))
        self.assertIn("NO_DELIVERY", codes(p))
        p = fixture()
        p["workshops"]["scierie"]["transport"]["buffer"] = 1
        self.assertIn("BUFFER", codes(p))
        self.assertIsNone(logistics.audit(p)["first_s"])

    def test_parallel_runs_with_partial_load(self):
        p = line()
        p["workshops"]["four"].update(machines=3, batch=2, store=6)
        p["workshops"]["four"]["transport"].update(payload=4, fleet=2)
        p["horizon_s"] = p["goal"]["by_s"] = 7
        r = logistics.audit(p)
        self.assertEqual(r["by_due"], 6)
        self.assertEqual(r["workshops"]["four"]["trips"], 2)

    def test_joint_cost_paid_only_when_all_inputs_present(self):
        p = fixture()
        p["horizon_s"] = p["goal"]["by_s"] = p["goal"]["first_by_s"] = 15
        r = logistics.audit(p)
        self.assertEqual(r["workshops"]["forge"]["received"], 1)
        self.assertEqual(r["workshops"]["scierie"]["received"], 2)
        self.assertEqual(r["workshops"]["assemblage"]["busy"], 0)

    def test_disconnected_cycle_or_shared_source(self):
        p = fixture()
        p["workshops"]["scierie"]["needs"] = {"forge": 1}
        with self.assertRaises(ValueError):
            logistics.audit(p)
        p["workshops"]["forge"]["needs"] = {"scierie": 2}
        p["workshops"]["assemblage"]["needs"] = {}
        with self.assertRaises(ValueError):
            logistics.audit(p)

    def test_invalid_inputs(self):
        for args in ({"machines": 0}, {"initial": 3}, {"batch": True}, {"cycle_s": .5},
                     {"needs": {"absent": 1}}, {"transport": {}}, {"unknown": 10}):
            p = line()
            p["workshops"]["four"].update(args)
            with self.subTest(args=args), self.assertRaises(ValueError):
                logistics.audit(p)
        for args in ({"horizon_s": 1000001}, {"horizon_s": 1}, {"workshops": []}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                logistics.audit(dict(line(), **args))

    def test_random_conservation(self):
        rng = random.Random(127)
        for _ in range(100):
            p = fixture()
            for item in p["workshops"].values():
                item.update(cycle_s=rng.randint(1, 25), machines=rng.randint(1, 4),
                            initial=rng.randint(0, item["store"]))
                t = item["transport"]
                t.update(go_s=rng.randint(1, 20), back_s=rng.randint(0, 10), fleet=rng.randint(1, 5),
                         payload=rng.randint(1, 5))
            result = logistics.audit(p)
            for key, s in result["workshops"].items():
                item = p["workshops"][key]
                self.assertTrue(all(v >= 0 for v in s.values()))
                self.assertLessEqual(s["busy"]*item["batch"]+s["ready"], item["store"])
                self.assertEqual(s["ready"]+s["shipped"], s["produced"]+item["initial"])
                self.assertEqual(s["deliveries"]+s["inbound"], s["shipped"])
                self.assertEqual(s["busy_machine_s"]+s["output_wait_machine_s"]+s["input_wait_machine_s"],
                                 p["horizon_s"]*item["machines"])
                self.assertLessEqual(s["away"], item["transport"]["fleet"])
                if key == "assemblage":
                    self.assertEqual(result["delivered"], s["deliveries"])
                else:
                    self.assertEqual(s["deliveries"], s["consumed"]+s["received"])
                    self.assertLessEqual(s["received"]+s["inbound"], item["transport"]["buffer"])

    def test_cli(self):
        for asset, code in (("logistics", 0), ("after", 2)):
            p = subprocess.run([sys.executable, "scripts/logistics.py", f"assets/{asset}.json", "--json"],
                               cwd=SKILL, capture_output=True, encoding="utf-8")
            self.assertEqual(p.returncode, code, p.stderr)
            if code == 0:
                self.assertEqual(json.loads(p.stdout)["goal_s"], 87)
            else:
                self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
