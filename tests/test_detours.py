import itertools
import json
from pathlib import Path
import random
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import detours


def sample():
    return json.loads((SKILL/"assets/detours.json").read_text(encoding="utf-8"))


class Detours(unittest.TestCase):
    def test_initial(self):
        r = detours.audit(sample())
        self.assertFalse(r["issues"])
        self.assertEqual((r["direct_steps"], r["current"]["steps"], r["current"]["repeat_pct"]), (10, 18, 0))
        self.assertEqual(r["tested"], 0)

    def test_try_one_change(self):
        d = sample()
        d["goals"]["alarme"] = [2,5]
        r = detours.audit(d)
        self.assertEqual(r["current"]["extra_steps"], 0)
        self.assertEqual(r["proposal"]["new"], [7,1])
        self.assertEqual(r["proposal"]["after"]["extra_steps"], 8)
        self.assertIn("DETOUR_LENGTH", str(r["issues"]))
        self.assertIn("alarme", detours.render(r))

    def test_excess_backtrack(self):
        d = sample()
        d["grid"][1] = "#.###########"
        d["grid"][3] = "#.#####.#...#"
        d.pop("candidates")
        r = detours.audit(d)
        self.assertEqual(r["issues"][0]["code"], "DETOUR_REPEAT")
        self.assertAlmostEqual(r["current"]["repeat_pct"], 100*4/18)

    def test_disconnected_goal(self):
        d = sample()
        d["grid"][1] = "#.#####.....#"
        d["grid"][2] = "#######.###.#"
        r = detours.audit(d)
        self.assertIsNone(r["current"])
        self.assertTrue(r["proposal"])
        self.assertEqual(r["issues"][0]["code"], "DETOUR_BLOCKED")

    def test_exit_cut(self):
        d = sample()
        d["grid"][-2] = "#.......###.#"
        d["grid"][-3] = "#.#####.#####"
        r = detours.audit(d)
        self.assertIsNone(r["direct_steps"])
        self.assertIsNone(r["proposal"])
        self.assertTrue(r["issues"])

    def test_over_budget(self):
        d = sample()
        d["targets"].update(min_extra_steps=80, max_extra_steps=90)
        r = detours.audit(d)
        self.assertIsNone(r["proposal"])
        self.assertEqual(r["issues"][-1]["code"], "NO_DETOUR_FIX")

    def test_invalid(self):
        for item in ({"start":[1,1]}, {"exit":[1,5]}, {"candidates":{"inconnu":[[7,1]]}},
                     {"goals":{}}, {"goals":{"a":[True,1]}}, {"candidates":{"sas":[[7,1],[7,1]]}},
                     {"candidates":{"alarme":[[1,1]]}}, {"candidates":{"sas":[[8,3]]}},
                     {"targets":{"min_extra_steps":2, "max_repeat_pct":101}}):
            with self.subTest(item=item), self.assertRaises(ValueError):
                detours.audit(dict(sample(), **item))

    def test_oracle_permutations(self):
        rng = random.Random(14)
        d = sample()
        d.pop("candidates")
        d.update(grid=["."*10]*10, start=[0,0], exit=[9,9])
        for _ in range(50):
            coords = rng.sample([(x,y) for x in range(1,9) for y in range(1,9)], 4)
            d["goals"] = {str(i):list(v) for i,v in enumerate(coords)}
            def length(order):
                points = ((0,0),)+order+((9,9),)
                return sum(abs(x-a)+abs(y-b) for (x,y),(a,b) in zip(points,points[1:]))
            self.assertEqual(detours.audit(d)["current"]["steps"],
                             min(map(length,itertools.permutations(coords))))
