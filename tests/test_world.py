import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import world


def line(seconds=100, reach=50):
    return dict(name="Test", roles={"r": dict(reach_s=reach, min_sites=1, max_sites=2, min_kinds=1)},
                nodes={"a": dict(zone="z", role="r", activity="pêche", refuge=True),
                       "b": dict(zone="z", role="r", activity="plongée")},
                links=[{"from": "a", "to": "b", "s": seconds, "role": "r", "both": True}],
                origins={"a": dict(trip_s=200, min_trips=0)})


def codes(result):
    return [issue["code"] for issue in result["issues"]]


class WorldTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((SKILL / "assets" / "world.json").read_text(encoding="utf-8"))

    def test_example_asymmetric_trips_and_zone_summary(self):
        r = world.audit(self.plan)
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["coverage_pct"], 100)
        self.assertEqual(r["origins"]["Port"]["too_far_s"]["Verger"], 232)
        self.assertEqual(r["origins"]["Relais"]["trips_s"]["Verger"], 213)
        self.assertEqual(r["routes"]["Montée"]["max_gap_s"], 96)
        self.assertEqual(r["routes"]["Descente"]["fastest_s"], 191)
        self.assertEqual(r["zones"]["Docks"]["kinds"], {"artisanat": 1, "sauvetage": 1})

    def test_endpoints_pass_but_middle_fails(self):
        r = world.audit(line(200))
        self.assertEqual(r["links"][0]["ranges_s"]["SPARSE"], [[50, 150]])
        self.assertCountEqual(codes(r), ["SPARSE", "VARIETY"])
        self.assertEqual(r["coverage_pct"], 50)
        self.assertEqual(r["links"][0]["min_sites"], 0)

    def test_single_point_overlap_and_subsecond_gap(self):
        p = line(0.6, 0.3)
        p["roles"]["r"]["max_sites"] = 1
        self.assertEqual(codes(world.audit(p)), [])
        p["links"][0]["s"] = 0.601
        r = world.audit(p)
        self.assertEqual(r["links"][0]["ranges_s"]["SPARSE"], [[0.3, 0.301]])
        self.assertAlmostEqual(r["coverage_pct"], 100 * 600 / 601)

    def test_crowd_inside_only(self):
        p = line(90)
        p["roles"]["r"]["max_sites"] = 1
        r = world.audit(p)
        self.assertEqual(codes(r), ["CROWD"])
        self.assertEqual(r["links"][0]["ranges_s"]["CROWD"], [[40, 50]])
        self.assertEqual(r["coverage_pct"], 100)

    def test_multiple_paths_do_not_duplicate_a_site(self):
        p = line(40, 100)
        del p["nodes"]["b"]["activity"]
        p["roles"]["r"]["max_sites"] = 1
        r = world.audit(p)
        self.assertEqual(codes(r), [])
        self.assertEqual(r["links"][0]["max_sites"], 1)
        self.assertEqual(r["nodes"]["b"]["nearby_s"], {"a": 40})

    def test_diversity_is_distinct_from_density(self):
        p = line(30)
        p["roles"]["r"]["min_kinds"] = 2
        p["nodes"]["b"]["activity"] = "pêche"
        r = world.audit(p)
        self.assertEqual(codes(r), ["VARIETY"] * 3)
        self.assertEqual(r["links"][0]["min_sites"], 2)

    def test_one_way_and_no_reversal_after_departure(self):
        p = line()
        del p["links"][0]["both"]
        p["origins"]["a"]["min_trips"] = 1
        p["roles"]["r"]["refuge_s"] = 110
        r = world.audit(p)
        self.assertEqual(r["origins"]["a"]["no_return"], ["b"])
        self.assertIn("TRIPS", codes(r))
        self.assertEqual(r["links"][0]["ranges_s"]["SPARSE"], [[0, 50]])
        self.assertEqual(r["links"][0]["ranges_s"]["REFUGE"], [[0, 100]])
        self.assertIsNone(r["nodes"]["b"]["refuge_s"])

    def test_retreat_desert_between_two_refuges(self):
        p = line()
        p["nodes"]["b"]["refuge"] = True
        p["roles"]["r"]["refuge_s"] = 35
        r = world.audit(p)
        self.assertEqual(codes(r), ["REFUGE"])
        self.assertEqual(r["links"][0]["ranges_s"]["REFUGE"], [[35, 65]])

    def test_isolation_is_relative_to_all_origins(self):
        p = line()
        p["nodes"]["c"] = dict(zone="z", role="r", activity="sprint")
        r = world.audit(p)
        self.assertEqual(r["isolated"], ["c"])
        self.assertEqual(r["origins"]["a"]["unreachable"], ["c"])
        self.assertIn("ISOLATED", codes(r))
        p["origins"]["c"] = dict(trip_s=500, min_trips=1)
        r = world.audit(p)
        self.assertEqual(r["isolated"], [])
        self.assertEqual(r["origins"]["c"]["unreachable"], ["a", "b"])
        self.assertEqual(r["origins"]["c"]["trips_s"], {})
        self.assertEqual(codes(r), ["TRIPS"])

    def test_repeated_sites_do_not_reset_cadence(self):
        p = line(10)
        p["routes"] = {"x": dict(path=["a", "b", "a", "b", "a"], min_gap_s=11, max_gap_s=28)}
        r = world.audit(p)
        self.assertCountEqual(codes(r), ["CLUSTER", "GAP"])
        self.assertEqual(r["routes"]["x"]["max_gap_s"], 30)
        self.assertIsNone(r["routes"]["x"]["fastest_s"])

    def test_fastest_witness_and_budget(self):
        p = self.plan
        p["links"].append({"from": "Halle", "to": "Relais", "s": 30, "role": "sentier"})
        r = world.audit(p)
        self.assertIn("SHORTCUT", codes(r))
        self.assertEqual(r["routes"]["Montée"]["fastest_s"], 54)
        self.assertEqual(r["routes"]["Montée"]["fastest_path"], ["Port", "Halle", "Relais"])
        self.assertEqual(r["routes"]["Descente"]["fastest_s"], 191)

    def test_empty_activities_quiet_role_and_no_refuge(self):
        p = line()
        for node in p["nodes"].values():
            del node["activity"]
        p["roles"]["r"].update(min_sites=0, min_kinds=0, max_sites=0)
        p["routes"] = {"x": dict(path=["a", "b"], max_gap_s=80, min_fastest_s=120)}
        r = world.audit(p)
        self.assertCountEqual(codes(r), ["GAP", "SHORT"])
        self.assertEqual(r["routes"]["x"]["max_gap_s"], 100)
        self.assertEqual(r["links"][0]["min_sites"], 0)

    def test_coverage_is_weighted_by_travel_time(self):
        p = line(200)
        p["nodes"]["c"] = dict(zone="z", role="r", activity="sprint")
        p["links"].append({"from": "b", "to": "c", "s": 50, "role": "r", "both": True})
        self.assertEqual(world.audit(p)["coverage_pct"], 60)

    def test_reject_invalid_routes_links_and_budgets(self):
        p = line()
        for obj, change in [(p, {"name": ""}), (p, {"origins": []}), (p, {"routes": {"x": {}}}),
                            (p, {"routes": {"x": dict(path=["a", "a"], max_gap_s=1)}}),
                            (p, {"routes": {"x": dict(path=["a", "b", "a"], max_gap_s=1, min_fastest_s=1)}}),
                            (p, {"links": p["links"] * 2}), (p["roles"]["r"], {"min_sites": 3}),
                            (p["roles"]["r"], {"max_sites": True}), (p["roles"]["r"], {"reach_s": -1}),
                            (p["nodes"]["b"], {"role": "zzz"}), (p["nodes"]["b"], {"refuge": 1}),
                            (p["origins"]["a"], {"min_trips": 1.5}), (p["links"][0], {"s": 0.0001}),
                            (p["links"][0], {"s": 0}), (p["links"][0], {"s": float("inf")}),
                            (p["links"][0], {"to": "x"}), (p["links"][0], {"both": "false"})]:
            with self.subTest(change=change):
                before = obj.copy()
                obj.update(change)
                with self.assertRaises(ValueError):
                    world.audit(p)
                obj.clear()
                obj.update(before)
        p["links"][0]["both"] = False
        p["routes"] = {"x": dict(path=["b", "a"], max_gap_s=2)}
        with self.assertRaises(ValueError):
            world.audit(p)

    def test_cli_json_and_statuses(self):
        ok = subprocess.run([sys.executable, "-B", "scripts/world.py", "assets/world.json", "--json"],
                            cwd=SKILL, capture_output=True)
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(json.loads(ok.stdout), world.audit(self.plan))
        out = io.StringIO()
        with patch.object(sys, "argv", ["world.py", "plan.json", "--json"]), \
                patch.object(sys, "stdout", out), patch.object(sys, "stderr", io.StringIO()):
            with patch.object(Path, "read_text", return_value=json.dumps(line(160))):
                self.assertEqual(world.main(), 1)
                self.assertEqual(json.loads(out.getvalue())["status"], "review")
            with patch.object(Path, "read_text", return_value='{"x":0,"x":1}'):
                self.assertEqual(world.main(), 2)


if __name__ == "__main__":
    unittest.main()
