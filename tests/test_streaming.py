import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import streaming


def example():
    return json.loads((SKILL / "assets" / "streaming.json").read_text(encoding="utf-8"))


def zone(name, start, end, lead=0, size=1, **options):
    return dict(id=name, visits=[[start, end]], resident_mib=2, transfer_mib=size, lead_m=lead, **options)


def route(*zones):
    return dict(name="Traversée", route=[[0, 0], [100, 10000]], zones=list(zones),
                warmup_ms=0, rate_mib_s=1, budget_mib=10)


def codes(r):
    return {i["code"] for i in r["issues"]}


class Streaming(unittest.TestCase):
    def test_return_and_memory_peak(self):
        r = streaming.audit(example())
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["reloads"], 1)
        self.assertEqual(r["peak"], dict(mib=630, at_ms=11000, zones=["port", "carrière", "tunnel"]))
        self.assertTrue(r["loads"][-1]["reload"])
        self.assertEqual(r["loads"][0]["ready_ms"], -300)
        self.assertEqual(r["visits"][-1]["load_index"], 4)

    def test_tunnel_at_high_speed(self):
        p = example()
        p["zones"][2]["lead_m"] = 40
        r = streaming.audit(p)
        self.assertEqual(codes(r), {"STREAM_LATE"})
        self.assertEqual(r["visits"][2]["late_ms"], 2250)
        self.assertEqual(r["loads"][2]["suggested_lead_m"], 130)
        p["zones"][2]["lead_m"] = 130
        self.assertFalse(streaming.audit(p)["issues"])

    def test_variable_speed_recommendation_rounds_up(self):
        p = route(zone("pont", 55, 80, latency_ms=51))
        p["route"] = [[0, 0], [50, 5000], [100, 6000]]
        r = streaming.audit(p)
        # 5100 - 1051 ms donne 40,49 m. Anticiper de 14,51 m.
        self.assertEqual(r["loads"][0]["suggested_lead_m"], 15)
        self.assertEqual(r["visits"][0]["late_ms"], 500)
        self.assertEqual(codes(r), {"MISSED_ZONE"})
        p["zones"][0]["lead_m"] = 15
        self.assertFalse(streaming.audit(p)["issues"])

    def test_initial_preload_and_shortfall(self):
        p = route(zone("A", 0, 40), zone("B", 5, 50, lead=10))
        p["warmup_ms"] = 1499
        r = streaming.audit(p)
        self.assertEqual(r["loads"][1]["required_warmup_ms"], 1500)
        self.assertEqual(r["loads"][1]["suggested_lead_m"], 5)
        self.assertEqual(r["visits"][1]["late_ms"], 1)
        p["warmup_ms"] = 1500
        self.assertFalse(streaming.audit(p)["issues"])

    def test_touching_reservations_release_before_allocating(self):
        p = route(zone("A", 10, 30, 10), zone("B", 40, 60, 10))
        p["budget_mib"] = 2
        r = streaming.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual(r["peak"]["mib"], 2)
        p["zones"][0]["hold_m"] = 1
        self.assertEqual(codes(streaming.audit(p)), {"MEMORY"})

    def test_merged_revisit_keeps_partial_data_and_later_return_reloads(self):
        z = zone("pont", 0, 1, 2, hold_m=2)
        z["visits"] = [[0, 4], [8, 24], [29, 60]]
        r = streaming.audit(route(z))
        self.assertEqual(len(r["loads"]), 2)
        self.assertEqual(r["reloads"], 1)
        self.assertEqual([x["state"] for x in r["visits"]], ["missed", "late", "late"])
        self.assertEqual([x["late_ms"] for x in r["visits"]], [400, 200, 800])
        self.assertEqual([x["load_index"] for x in r["visits"]], [0, 0, 1])

    def test_expired_request_never_interrupts_active_load(self):
        p = route(zone("A", 1, 80, 1, 4), zone("B", 10, 20, 1), zone("C", 50, 70, 29))
        r = streaming.audit(p)
        self.assertEqual(r["loads"][0]["ready_ms"], 4000)
        self.assertIsNone(r["loads"][1]["start_ms"])
        self.assertIsNone(r["loads"][1]["ready_ms"])
        self.assertEqual(r["loads"][1]["queue_ms"], 1100)
        self.assertEqual(r["loads"][2]["start_ms"], 4000)
        self.assertEqual(r["visits"][2]["state"], "ready")

    def test_cancel_transfer_releases_lane(self):
        p = route(zone("A", 0, 20, size=5), zone("B", 30, 60, 20))
        r = streaming.audit(p)
        self.assertIsNone(r["loads"][0]["ready_ms"])
        self.assertEqual(r["loads"][1]["queue_ms"], 1000)
        self.assertEqual(r["loads"][1]["ready_ms"], 3000)
        self.assertEqual(codes(r), {"MISSED_ZONE"})

    def test_identical_request_times_and_fractional_service(self):
        p = route(zone("B", 30, 60, 30), zone("C", 20, 60, 20), zone("A", 30, 60, 30))
        p.update(rate_mib_s=3, route=[[0, 0], [100, 3334]])
        r = streaming.audit(p)
        self.assertEqual([x["zone"] for x in r["loads"]], ["C", "A", "B"])
        self.assertEqual(r["loads"][-1]["ready_ms"], 1000)
        self.assertFalse(r["issues"])

    def test_random_fifo_against_per_meter_simulation(self):
        rng = random.Random(52)
        for case in range(100):
            visits = {}
            zones = []
            for index in range(rng.randint(1, 10)):
                start = rng.randint(0, 90)
                end = rng.randint(start+1, 100)
                key = str(index)
                lead = rng.randint(0, 40)
                size = rng.randint(1, 3)
                zones.append(zone(key, start, end, lead, size))
                visits[key] = (max(0, start-lead), start, end, 10*size)
            # Une seconde de débit vaut 10 m sur cette trace.
            remaining = {k: v[3] for k, v in visits.items()}
            absent = dict.fromkeys(visits, 0)
            peak = 0
            for x in range(100):
                active = [k for k, v in visits.items() if v[0] <= x < v[2]]
                peak = max(peak, 2*len(active))
                pending = [k for k in active if remaining[k]]
                for k in pending:
                    absent[k] += int(visits[k][1] <= x)
                if pending:
                    first = min(pending, key=lambda k: (visits[k][:2], k))
                    remaining[first] -= 1
            r = streaming.audit(route(*zones))
            with self.subTest(case=case):
                self.assertEqual(r["peak"]["mib"], peak)
                self.assertEqual({v["zone"]: v["late_ms"] for v in r["visits"]},
                                 {k: missed*100 for k, missed in absent.items()})

    def test_invalid_inputs(self):
        z = zone("A", 0, 30)
        p = route(z)
        for change in (dict(warmup_ms=-1), dict(budget_mib=0), dict(rate_mib_s=True), dict(zones=[]),
                       dict(zones=[z, z]), dict(route=[[0, 0], [10, 10], [11, 10]]),
                       dict(route=[[1, 0], [30, 30]]), dict(route=[[0, 0], [0, 10]]),
                       dict(route=[[0, 0]]*50_001), dict(other="inconnu")):
            with self.assertRaises(ValueError):
                streaming.audit(dict(p, **change))
        for edit in (dict(visits=[]), dict(visits=[[0, 3], [2, 4]]), dict(visits=[[3, 3]]),
                     dict(visits=[[1, 101]]), dict(visits=[[0, 1]]*20_001), dict(transfer_mib=0),
                     dict(resident_mib=False), dict(lead_m=1.5), dict(hold_m=-1), dict(id=" ")):
            with self.assertRaises(ValueError):
                streaming.audit(route(dict(z, **edit)))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "route.json"
            cmd = [sys.executable, "scripts/streaming.py", str(file)]
            for data, code in ((example(), 0), (route(zone("A", 0, 1)), 1), ({}, 2)):
                file.write_text(json.dumps(data), encoding="utf-8-sig")
                run = subprocess.run(cmd+["--json"], cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, code, run.stderr)
                if code < 2:
                    self.assertIn("peak", json.loads(run.stdout))
            run = subprocess.run(cmd[:-1]+["assets/streaming.json"], cwd=SKILL,
                                 capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("630 Mio", run.stdout)


if __name__ == "__main__":
    unittest.main()
