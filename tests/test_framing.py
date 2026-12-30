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
import framing


def example():
    return json.loads((SKILL / "assets" / "framing.json").read_text(encoding="utf-8"))


def layer(key, kind, rect):
    return dict(id=key, kind=kind, rect=list(rect))


def view(*items, minimum=100):
    return dict(size=[10, 10], layers=list(items), required={"signal": dict(min_visible_pct=minimum)},
                max_fill_pct=100)


def pixels(rect):
    x, y, u, v = rect
    return set(itertools.product(range(x, u), range(y, v)))


def projected(frame, removed):
    """Peindre les couches sur une grille de pixels entiers, sans recourir à la géométrie du module."""
    occupied, covered, enemies, marks = set(), set(), 0, {}
    screen = pixels((0, 0, *frame["size"]))
    for item in frame["layers"]:
        if item["id"] in removed:
            continue
        full = pixels(item["rect"])
        visible = (screen & full) - covered
        if item["kind"] == "enemy" and visible:
            enemies += 1
        if item["kind"] != "cue":
            occupied |= (screen & full)
        if item["id"] in frame["required"]:
            marks[item["id"]] = (len(visible), 100*len(visible)/len(full))
        covered |= full
    return 100*len(occupied)/len(screen), enemies, marks


def best_adjustment(spec):
    choices = spec["adjustable"]
    correct = []
    for flags in itertools.product((False, True), repeat=len(choices)):
        moved = sorted(k for k, flag in zip(choices, flags) if flag)
        for frame in spec["frames"].values():
            fill, enemies, marks = projected(frame, moved)
            if fill > frame["max_fill_pct"] or enemies > frame.get("max_enemies", enemies):
                break
            if any(k not in marks or marks[k][0] < rule.get("min_area_px", 0) or
                   marks[k][1] < rule["min_visible_pct"] for k, rule in frame["required"].items()):
                break
        else:
            correct.append((len(moved), sum(choices[k] for k in moved), moved))
    return min(correct, default=None)


class Framing(unittest.TestCase):
    def test_reference(self):
        r = framing.audit(example())
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["tested"], 1)
        self.assertIsNone(r["proposal"])
        self.assertEqual(r["frames"]["bureau"]["marks"]["signal"]["visible_pct"], 100)
        mobile = r["frames"]["mobile"]["marks"]["signal"]
        self.assertEqual(mobile["blockers"], ["fanion"])
        self.assertEqual(mobile["area_px"], 107*102 - 66*8)

    def test_mobile_correction_rechecked_on_desktop(self):
        p = example()
        p["frames"]["mobile"]["required"]["signal"]["min_visible_pct"] = 98
        r = framing.audit(p)
        self.assertEqual([i["code"] for i in r["issues"]], ["MASKED"])
        self.assertEqual(r["proposal"]["move"], ["fanion"])
        self.assertEqual(r["proposal"]["cost"], 2)
        for frame in r["proposal"]["frames"].values():
            self.assertEqual(frame["marks"]["signal"]["visible_pct"], 100)
        self.assertIn("fanion", framing.render(r))

    def test_occlusion_offscreen_and_order(self):
        rect = (-1, 0, 4, 5)
        front = layer("acteur", "actor", (0, 0, 2, 5))
        back = layer("caisse", "decor", (0, 0, 10, 10))
        f = view(front, layer("signal", "cue", rect), back, minimum=40)
        r = framing.audit(dict(name="Partiel", frames={"A": f}))
        mark = r["frames"]["A"]["marks"]["signal"]
        self.assertTrue(mark["clipped"])
        self.assertEqual((mark["area_px"], mark["visible_pct"]), (10, 40))
        self.assertEqual(mark["blockers"], ["acteur"])
        self.assertFalse(r["issues"])
        f["required"]["signal"]["min_area_px"] = 11
        self.assertEqual(framing.audit(dict(name="Partiel", frames={"A": f}))["issues"][0]["code"], "MASKED")

    def test_no_double_counting_and_touching_edges(self):
        f = view(layer("A", "hud", (0, 0, 7, 5)),
                 layer("B", "actor", (3, 0, 10, 5)),
                 layer("signal", "cue", (0, 0, 10, 10)), minimum=50)
        r = framing.audit(dict(name="Double", frames={"A": f}))
        self.assertEqual(r["frames"]["A"]["fill_pct"], 50)
        self.assertEqual(r["frames"]["A"]["marks"]["signal"]["area_px"], 50)
        self.assertIsNone(framing.clip([0, 0, 4, 5], [4, 0, 8, 5]))
        self.assertEqual(framing.union([(0, 0, .5, 1), (.25, .25, 1, .75)]), .75)

    def test_correction_that_reveals_enemy_is_rejected(self):
        f = view(layer("drap", "decor", (0, 0, 10, 10)), layer("signal", "cue", (0, 0, 4, 5)),
                 layer("A", "enemy", (5, 5, 9, 9)))
        f.update(max_enemies=0)
        p = dict(name="Révélation", frames={"A": f}, adjustable={"drap": 2})
        r = framing.audit(p)
        self.assertIsNone(r["proposal"])
        self.assertEqual(r["frames"]["A"]["enemies"], 0)
        self.assertEqual(r["tested"], 2)
        del p["adjustable"]
        f["layers"].pop(0)
        self.assertEqual(framing.audit(p)["issues"][0]["code"], "SCREEN_ENEMIES")

    def test_missing_and_fully_clipped(self):
        f = view(layer("signal", "cue", (10, -5, 14, 8)))
        r = framing.audit(dict(name="Hors cadre", frames={"A": f, "B": view()}))
        self.assertEqual({i["code"] for i in r["issues"]}, {"MISSING_CUE", "MASKED"})
        self.assertEqual(r["frames"]["A"]["marks"]["signal"]["area_px"], 0)

    def test_protected_roles_across_all_views(self):
        for kind in ("enemy", "actor", "hud", "cue"):
            p = example()
            p["frames"]["mobile"]["layers"][1]["kind"] = kind
            with self.assertRaises(ValueError):
                framing.audit(p)
        p = example()
        p["frames"]["mobile"]["required"]["fanion"] = dict(min_visible_pct=15)
        with self.assertRaises(ValueError):
            framing.audit(p)

    def test_union_matches_300_integer_paintings(self):
        rng = random.Random(770)
        for _ in range(300):
            boxes = []
            for n in range(rng.randrange(12)):
                x, u = sorted(rng.sample(range(-4, 11), 2))
                y, v = sorted(rng.sample(range(-3, 9), 2))
                boxes.append((x, y, u, v))
            self.assertEqual(framing.union(boxes), len(set().union(*(pixels(b) for b in boxes))))

    def test_projected_grid_and_optimal_corrections(self):
        rng = random.Random(364)
        found = set()
        for _ in range(100):
            spec = dict(name="Écrans", frames={}, adjustable={key: rng.randint(0, 4) for key in "ABC"})
            for screen in ("bureau", "mobile"):
                stack = []
                for key, kind in zip("ABCXY", ["decor"]*3+["enemy", "hud"]):
                    x, u = sorted(rng.sample(range(-2, 13), 2))
                    y, v = sorted(rng.sample(range(-2, 13), 2))
                    stack.append(layer(key, kind, (x, y, u, v)))
                stack.insert(rng.randrange(6), layer("signal", "cue", (-1, 1, 7, 9)))
                frame = view(*stack, minimum=rng.choice([15, 35, 75]))
                frame.update(max_fill_pct=rng.randint(30, 95), max_enemies=rng.choice([0, 1, 1]))
                spec["frames"][screen] = frame
            r = framing.audit(spec)
            for key, frame in spec["frames"].items():
                fill, enemies, marks = projected(frame, [])
                result = r["frames"][key]
                self.assertEqual(result["fill_pct"], fill)
                self.assertEqual(result["enemies"], enemies)
                mark = result["marks"]["signal"]
                self.assertEqual((mark["area_px"], mark["visible_pct"]), marks["signal"])
            expected = best_adjustment(spec)
            proposal = r["proposal"]
            actual = ((len(proposal["move"]), proposal["cost"], proposal["move"]) if proposal else
                      None if r["issues"] else (0, 0, []))
            self.assertEqual(expected, actual, spec)
            found.add((bool(r["issues"]), bool(proposal)))
        self.assertEqual(found, {(False, False), (True, False), (True, True)})

    def test_validation(self):
        for mutation in (lambda p: p.update(frames={}),
                         lambda p: p.update(adjustable={"astéroïde": 0}),
                         lambda p: p["frames"]["bureau"].update(size=[390, False]),
                         lambda p: p["frames"]["mobile"]["layers"][0].update(rect=[0, 5, 10, 5]),
                         lambda p: p["frames"]["mobile"]["layers"][0].update(rect=[0, 0, float("inf"), 5]),
                         lambda p: p["frames"]["mobile"]["layers"][0].update(id="fanion"),
                         lambda p: p["frames"]["mobile"].update(max_fill_pct=101),
                         lambda p: p["frames"]["mobile"]["required"]["signal"].update(min_visible_pct=0)):
            p = example()
            mutation(p)
            with self.assertRaises(ValueError):
                framing.audit(p)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            src = Path(root) / "écran.json"
            def invoke():
                return subprocess.run([sys.executable, str(SKILL / "scripts/framing.py"), str(src), "--json"],
                                      capture_output=True, encoding="utf-8")
            p = example()
            for code in (0, 1):
                src.write_text(json.dumps(p), encoding="utf-8-sig")
                run = invoke()
                self.assertEqual(run.returncode, code, run.stderr)
                self.assertEqual(json.loads(run.stdout), framing.audit(p))
                p["frames"]["mobile"]["required"]["signal"]["min_visible_pct"] = 98
            src.write_text('{"name":0,"name":1}', encoding="utf-8")
            self.assertEqual(invoke().returncode, 2)
