from itertools import product
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import clearance


def example():
    return json.loads((SKILL / "assets" / "clearance.json").read_text(encoding="utf-8"))


def route(plan, name="Montée"):
    return clearance.audit(plan)["trips"][name]


def codes(plan):
    return {i["code"] for i in clearance.audit(plan)["issues"]}


class Clearance(unittest.TestCase):
    def test_examples(self):
        plan = example()
        self.assertFalse(codes(plan))
        going = route(plan)
        back = route(plan, "Retour")
        self.assertEqual(going["run"], 12)
        self.assertEqual([x["station"] for x in going["changes"]], ["Palier", "Puits"])
        self.assertEqual([x["station"] for x in back["changes"]], ["Puits", "Palier"])
        self.assertAlmostEqual(going["min_free"], .1)
        self.assertAlmostEqual(going["sections"][2]["slope_deg"], math.degrees(math.atan(.2)))
        self.assertAlmostEqual(back["sections"][0]["slope_deg"], -math.degrees(math.atan(.2)))
        self.assertAlmostEqual(back["sections"][2]["step"], -.18)

    def test_one_way_stair(self):
        p = example()
        p["postures"]["debout"]["max_step_up"] = .15
        self.assertFalse(route(p)["passable"])
        self.assertTrue(route(p, "Retour")["passable"])
        self.assertIn("STEP_UP", codes(p))

    def test_downhill_restriction(self):
        p = example()
        p["postures"]["debout"]["max_down_deg"] = 10
        self.assertFalse(route(p, "Retour")["passable"])
        self.assertTrue(route(p)["passable"])
        self.assertIn("SLOPE", codes(p))

    def test_tread_depth(self):
        p = example()
        p["sections"][0]["steps"] = 12
        self.assertIn("TREAD", codes(p))

    def test_stations_must_allow_both_poses(self):
        p = example()
        p["stations"][1]["headroom"] = 1.65
        self.assertIn("HEADROOM", codes(p))
        self.assertFalse(route(p)["passable"])

    def test_cannot_switch_anywhere(self):
        p = example()
        p["stations"][1]["change"] = False
        self.assertIn("POSTURE", codes(p))
        self.assertEqual(route(p)["blocked_at"], "Conduite")

    def test_endpoint_pose_must_fit(self):
        p = example()
        p["stations"][0]["width"] = .8
        self.assertEqual(route(p)["blocked_at"], "Quai")
        self.assertIn("WIDTH", codes(p))
        p = example()
        p["trips"]["Montée"]["finish"] = "accroupi"
        self.assertEqual(route(p)["blocked_at"], "Vigie")
        p["stations"][-1]["change"] = True
        self.assertTrue(route(p)["passable"])

    def test_clearance_per_side_and_exact_threshold(self):
        p = example()
        p["sections"][1].update(width=.96, headroom=1.2)
        self.assertTrue(route(p)["passable"])
        self.assertAlmostEqual(route(p)["min_free"], 0)
        p["sections"][1].update(width=.95, headroom=1.19)
        self.assertTrue({"WIDTH", "HEADROOM"} <= codes(p))

    def test_no_crouch_for_cargo(self):
        p = example()
        p["trips"]["Retour"]["allowed"] = ["debout"]
        self.assertTrue(route(p)["passable"])
        self.assertFalse(route(p, "Retour")["passable"])
        self.assertIn("HEADROOM", codes(p))

    def test_anticipate_a_future_narrow_section(self):
        p = example()
        p["sections"][1]["headroom"] = 2.4
        p["stations"][2]["change"] = False
        p["stations"][3]["change"] = True
        p["postures"]["accroupi"]["max_up_deg"] = 16
        p["sections"][2]["headroom"] = 1.6
        trip = route(p)
        self.assertEqual([s["posture"] for s in trip["sections"]], ["debout", "accroupi", "accroupi"])
        self.assertEqual([s["station"] for s in trip["changes"]], ["Palier", "Vigie"])

    def test_minimum_switch_count_vs_enumeration(self):
        rng = random.Random(17)
        p = example()
        for stop in p["stations"]:
            stop["at"][1] = 0
        del p["sections"][0]["steps"]
        for _ in range(90):
            for stop in p["stations"]:
                stop["change"] = rng.choice([True, False])
            for sec in p["sections"]:
                sec["headroom"] = rng.choice([1.5, 2.2])
                sec["width"] = rng.choice([.92, 1.15])
            candidates = []
            for sequence in product(("debout", "accroupi"), repeat=3):
                poses = ("debout", *sequence, "debout")
                switches = [i for i in range(4) if poses[i] != poses[i+1]]
                if not all(p["stations"][i]["change"] for i in switches):
                    continue
                if all(section["width"] >= p["postures"][name]["width"]+.2 and
                       section["headroom"] >= p["postures"][name]["height"]+.08
                       for section, name in zip(p["sections"], sequence)):
                    candidates.append(len(switches))
            trip = route(p)
            self.assertEqual(trip["passable"], bool(candidates))
            if candidates:
                self.assertEqual(len(trip["changes"]), min(candidates))

    def test_bad_values_and_vertical_teleport(self):
        for path, k, v in [
            (("stations", 0), "at", [1, 2]), (("stations", 1), "at", [0, 3, 0]),
            (("stations", 0), "change", 1), (("sections", 0), "steps", False),
            (("sections", 1), "steps", 5), (("postures", "debout"), "max_up_deg", 90),
            (("postures", "debout"), "height", math.nan), (("trips", "Montée"), "allowed", []),
            (("trips", "Retour"), "reverse", 0), (("stations", 2), "name", "Quai"),
        ]:
            p = example()
            p[path[0]][path[1]][k] = v
            with self.subTest(path=path, k=k), self.assertRaises(ValueError):
                clearance.audit(p)

    def test_cli(self):
        p = example()
        p["sections"][1]["width"] = .7
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "profil.json"
            for data, code in ((example(), 0), (p, 1), ([], 2)):
                target.write_text(json.dumps(data), encoding="utf-8")
                cmd = [sys.executable, "scripts/clearance.py", str(target), "--json"]
                r = subprocess.run(cmd, cwd=SKILL, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code != 2:
                    self.assertIn("trips", json.loads(r.stdout))


if __name__ == "__main__":
    unittest.main()
