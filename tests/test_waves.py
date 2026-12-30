import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import encounters
import waves


def example():
    return json.loads((SKILL / "assets" / "waves.json").read_text(encoding="utf-8"))


def pair():
    return dict(name="Mur", max_pressure=5, max_active=6, zones={"N": {"max_active": 5}},
                roles={"A": {"weight": 1, "duration_ms": 3}},
                entries={"porte": {"zone": "N", "capacity": 4, "accepts": ["A"]}},
                waves=[dict(id=str(n), zone="N", starts_ms=[n], total=[1, 2, 3], roles={"A": [1, 2, 3]})
                       for n in (0, 2)])


def compare(p):
    # Enumération indépendante de deux vagues, un rôle et une entrée.
    wave1, wave2 = p["waves"]
    entry, role = p["entries"]["porte"], p["roles"]["A"]
    answers = []
    for t, u, a, b in itertools.product(wave1["starts_ms"], wave2["starts_ms"], range(1, 4), range(1, 4)):
        if t > u or 0 < u-t < entry.get("cooldown_ms", 0):
            continue
        load = a+b if t == u else max(a, b)
        peak = a+b if u-t < role["duration_ms"] else max(a, b)
        if load > entry["capacity"] or peak > min(p["max_active"], p["zones"]["N"]["max_active"]):
            continue
        if peak*role["weight"] > p["max_pressure"]:
            continue
        answers.append((2*(abs(a-2)+abs(b-2)), peak*role["weight"],
                        (a+b)**2 if t == u else a*a+b*b, t+u))
    return min(answers, default=None)


class Waves(unittest.TestCase):
    def test_example(self):
        p = example()
        r = waves.audit(p)
        self.assertTrue(r["complete"])
        self.assertIsNotNone(r["schedule"])
        self.assertEqual((r["peak_active"], r["peak_pressure"], r["deviation"]), (6, 8, 0))
        self.assertEqual([w["start_ms"] for w in r["schedule"]], [0, 7000, 10000])
        self.assertEqual([w["active"] for w in r["schedule"]], [3, 4, 6])
        for row in r["schedule"]:
            self.assertEqual(sum(sum(m.values()) for m in row["entries"].values()), row["count"])
            for gate, split in row["entries"].items():
                e = p["entries"][gate]
                self.assertTrue(split.keys() <= set(e["accepts"]))
                self.assertLessEqual(sum(split.values()), e["capacity"])
                self.assertEqual(e["zone"], row["zone"])

    def test_encounters_compatible(self):
        r = waves.audit(example())
        rendered = encounters.audit(dict(name="Port", reaction_ms=300, energy=0, max_pressure=8,
                                         waves=r["encounter_waves"], answers={}, attacks={}))
        self.assertEqual(rendered["windows"], r["windows"])
        self.assertFalse(rendered["issues"])

    def test_pressure_bound(self):
        p = example()
        p["max_pressure"] = 1
        r = waves.audit(p)
        self.assertEqual(r["issues"][0]["code"], "NO_WAVE_PLAN")
        self.assertIsNone(r["schedule"])
        self.assertIsNone(r["peak_active"])
        self.assertTrue(r["rejected"]["pressure"])

    def test_split_over_more_than_one_entry(self):
        p = pair()
        p["entries"]["trappe"] = p["entries"]["porte"].copy()
        p["waves"].pop()
        r = waves.audit(p)
        self.assertEqual(r["schedule"][0]["entries"], {"trappe": {"A": 1}, "porte": {"A": 1}})

    def test_mandatory_minimum_and_closed_zone(self):
        p = pair()
        p["zones"]["S"] = dict(max_active=6)
        p["waves"][0]["zone"] = "S"
        r = waves.audit(p)
        self.assertIsNone(r["schedule"])
        self.assertGreater(r["rejected"]["entry"], 0)
        p["entries"]["porte2"] = dict(p["entries"]["porte"], zone="S")
        self.assertIsNotNone(waves.audit(p)["schedule"])

    def test_same_time_respects_shared_capacity(self):
        p = pair()
        p["entries"]["porte"]["capacity"] = 3
        p["waves"][1]["starts_ms"] = [0]
        r = waves.audit(p)
        self.assertEqual(r["peak_active"], 3)
        self.assertEqual(r["deviation"], 2)
        self.assertEqual(r["schedule"][-1]["active"], 3)
        p["entries"]["porte"]["capacity"] = 1
        self.assertIsNone(waves.audit(p)["schedule"])

    def test_ends_are_exclusive_and_cooldown(self):
        p = pair()
        p["entries"]["porte"]["cooldown_ms"] = 3
        p["max_active"] = 2
        self.assertIsNone(waves.audit(p)["schedule"])
        p["waves"][1]["starts_ms"] = [3]
        r = waves.audit(p)
        self.assertEqual(r["peak_active"], 2)
        self.assertEqual(r["deviation"], 0)

    def test_zone_pressure_and_global_capacity(self):
        p = pair()
        p["zones"]["N"]["max_pressure"] = 2
        r = waves.audit(p)
        self.assertEqual(r["peak_active"], 2)
        self.assertEqual(r["deviation"], 4)
        p["max_active"] = 1
        self.assertIsNone(waves.audit(p)["schedule"])

    def test_search_limit_and_partial_proposal(self):
        p = pair()
        p["max_states"] = 1
        r = waves.audit(p)
        self.assertFalse(r["complete"])
        self.assertIsNone(r["schedule"])
        self.assertEqual(r["issues"][0]["code"], "SEARCH_LIMIT")
        full = waves.audit(pair())
        p["max_states"] = full["states"]-1
        r = waves.audit(p)
        self.assertFalse(r["complete"])
        self.assertIsNotNone(r["schedule"])
        self.assertEqual(r["status"], "review")

    def test_exhaustive_small_schedules(self):
        rng = random.Random(924)
        for trial in range(150):
            p = pair()
            p["waves"][0]["starts_ms"] = sorted(rng.sample(range(4), 2))
            p["waves"][1]["starts_ms"] = sorted(rng.sample(range(6), 3))
            p["max_pressure"] = rng.randint(1, 18)
            p["max_active"] = rng.randint(1, 6)
            p["zones"]["N"]["max_active"] = rng.randint(1, 6)
            p["roles"]["A"].update(weight=rng.randint(1, 3), duration_ms=rng.randint(1, 5))
            p["entries"]["porte"].update(cooldown_ms=rng.randint(0, 5), capacity=rng.randint(1, 6))
            result = waves.audit(p)
            self.assertTrue(result["complete"])
            expect = compare(p)
            if expect is None:
                self.assertIsNone(result["schedule"], trial)
            else:
                x, y = result["schedule"]
                t, u, a, b = x["start_ms"], y["start_ms"], x["count"], y["count"]
                self.assertEqual((result["deviation"], result["peak_pressure"],
                                  (a+b)**2 if t == u else a*a+b*b, t+u), expect, trial)

    def test_invalid(self):
        for change in (lambda p: p.update(max_states=0), lambda p: p.update(max_active=True),
                       lambda p: p["waves"][0].update(id="2"), lambda p: p["roles"]["A"].update(weight=0),
                       lambda p: p["entries"]["porte"].update(accepts=["A", "A"]),
                       lambda p: p["entries"]["porte"].update(zone="inconnue"),
                       lambda p: p["waves"][0].update(starts_ms=[1, 1]),
                       lambda p: p["waves"][0].update(starts_ms=[True]),
                       lambda p: p["waves"][0].update(total=[2, 1, 3]),
                       lambda p: p["waves"][0].update(roles={"A": [0, 3.5, 4]}),
                       lambda p: p["waves"][0].update(roles={"X": [1, 2, 3]}),
                       lambda p: p["waves"][0].update(role=None)):
            p = pair()
            change(p)
            with self.subTest(p=p), self.assertRaises(ValueError):
                waves.audit(p)

    def test_cli(self):
        p = example()
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "vagues.json"
            for pressure, code in ((8, 0), (1, 1), (-1, 2)):
                p["max_pressure"] = pressure
                data.write_text(json.dumps(p), encoding="utf-8")
                cmd = [sys.executable, str(SKILL / "scripts" / "waves.py"), str(data), "--json"]
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(r.returncode, code, r.stderr)
                if code < 2:
                    self.assertEqual(json.loads(r.stdout), waves.audit(p))
                else:
                    self.assertNotIn("Traceback", r.stderr)
