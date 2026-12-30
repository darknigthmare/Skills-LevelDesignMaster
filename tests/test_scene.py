from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import review
import scene


def example(name="scene.json"):
    return json.loads((SKILL / "assets" / name).read_text(encoding="utf-8"))


def entity(plan, key):
    return next(e for e in plan["capture"]["entities"] if e["id"] == key)


def codes(r):
    return [i["code"] for i in r["issues"]]


class Scene(unittest.TestCase):
    def test_islands_match_by_id_and_track_inactive_instances(self):
        plan = example()
        plan["capture"]["entities"].reverse()
        before = deepcopy(plan)
        r = scene.audit(plan)
        self.assertEqual(plan, before)
        self.assertEqual(r["status"], "within_model")
        self.assertEqual((r["source"], r["build"]), ("synthetic", "simulation-03"))
        self.assertEqual(r["roles"]["ennemi"], {"loaded": 2, "active": 1})
        self.assertEqual(r["roles"]["sortie"], {"loaded": 1, "active": 1})
        self.assertEqual(set(r["matches"]), set(plan["anchors"]))
        self.assertEqual(set(r["span"]["pair"]), {"quai", "bac"})
        self.assertEqual(r["span"]["pct"], 100)
        self.assertIn("100.0 %", scene.render(r))
        self.assertEqual(json.loads(json.dumps(r, allow_nan=False)), r)

    def test_half_scale_independent_of_position_tolerance(self):
        p = example()
        p["tolerance"] = 1000
        for e in p["capture"]["entities"]:
            e["at"] = [x/2 for x in e["at"]]
        r = scene.audit(p)
        self.assertEqual(codes(r), ["SHRUNK"])
        self.assertAlmostEqual(r["span"]["pct"], 50)
        p["min_span_pct"] = 50
        self.assertFalse(scene.audit(p)["issues"])

    def test_missing_endpoint_never_uses_an_unrelated_distant_object(self):
        p = example()
        p["capture"]["entities"].remove(entity(p, "bac"))
        entity(p, "bouée")["at"] = [800, 900]
        r = scene.audit(p)
        self.assertEqual(r["missing"], ["bac"])
        self.assertEqual(codes(r), ["MISSING_ANCHOR"])
        self.assertIsNone(r["span"])
        self.assertNotIn("bac", r["matches"])

    def test_empty_capture_counts_loaded_and_active_deficits(self):
        p = example()
        p["capture"]["entities"] = []
        r = scene.audit(p)
        self.assertEqual(set(r["missing"]), set(p["anchors"]))
        self.assertEqual(codes(r).count("SCENE_COUNT"), 6)
        self.assertEqual(r["roles"]["décor"], dict(loaded=0, active=0))
        self.assertEqual(r["matches"], {})
        self.assertTrue(scene.render(r))

    def test_wrong_scene_phase_and_placeholder(self):
        p = example()
        p["capture"].update(source="game", scene="eaux hautes", phase="arrivée")
        entity(p, "renfort")["placeholder"] = True
        r = scene.audit(p)
        self.assertEqual(codes(r).count("WRONG_SCENE"), 2)
        self.assertIn("PLACEHOLDER", codes(r))
        self.assertEqual((r["source"], r["phase"]), ("game", "arrivée"))

    def test_duplicate_roles_and_activation(self):
        p = example()
        p["capture"]["entities"].append(dict(entity(p, "guetteur")))
        entity(p, "écluse").update(role="décor", active=False)
        r = scene.audit(p)
        self.assertEqual(set(codes(r)), {"DUPLICATE_ID", "SCENE_COUNT", "ROLE_CHANGED", "ACTIVATION"})
        self.assertEqual(r["roles"]["ennemi"], dict(loaded=3, active=2))
        self.assertEqual(r["roles"]["commande"], dict(loaded=1, active=1))

    def test_local_tolerance_is_euclidean_in_three_dimensions(self):
        p = example()
        p["dimensions"] = 3
        for item in list(p["anchors"].values()) + p["capture"]["entities"]:
            item["at"].append(0)
        p["anchors"]["tour"]["tolerance"] = 5
        entity(p, "tour")["at"] = [355, 352, 4]
        r = scene.audit(p)
        self.assertFalse(r["issues"])
        self.assertEqual(r["matches"]["tour"]["error"], 5)
        entity(p, "tour")["at"][2] = 4.1
        self.assertEqual(codes(scene.audit(p)), ["DISPLACED"])

    def test_span_requires_distinct_positions_only_when_requested(self):
        p = example()
        p["anchors"] = {"quai": p["anchors"]["quai"]}
        with self.assertRaises(ValueError):
            scene.audit(p)
        p["anchors"]["bac"] = deepcopy(p["anchors"]["quai"])
        with self.assertRaises(ValueError):
            scene.audit(p)
        del p["min_span_pct"], p["anchors"]["bac"]
        self.assertIsNone(scene.audit(p)["span"])

    def test_invalid_contracts_and_limits(self):
        p = example()
        for change in (dict(tolerance=-1), dict(min_span_pct=101), dict(dimensions=True), dict(anchors={}),
                       dict(limits=[]), dict(targets=[]), dict(unit="cm"),
                       dict(anchors={str(i): p["anchors"]["bac"] for i in range(1501)})):
            with self.assertRaises(ValueError):
                scene.audit(dict(p, **change))
        for change in (dict(source="estimate"), dict(build=" "), dict(entities=[{}]*50001),
                       dict(entities=None), dict(phase="")):
            with self.assertRaises(ValueError):
                scene.audit(dict(p, capture=dict(p["capture"], **change)))
        for change in (dict(at=[True, 1]), dict(at=[1]), dict(at=[0, float("inf")]),
                       dict(at=[0, float("nan")]), dict(at=[0, 1e11]), dict(placeholder=0),
                       dict(id=""), dict(role=" "), dict(active=1)):
            q = example()
            entity(q, "quai").update(change)
            with self.assertRaises(ValueError):
                scene.audit(q)
        for limits in (dict(loaded=[0, 1], active=[2, 3]), dict(loaded=[1, 0], active=[0, 1]),
                       dict(loaded=[0, True], active=[0, 1]), dict(loaded=[0, 2])):
            with self.assertRaises(ValueError):
                scene.audit(dict(p, limits={"décor": limits}))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "carte.json"
            cmd = [sys.executable, str(SKILL / "scripts" / "scene.py"), str(path), "--json"]
            for active, code in ((True, 0), (False, 1), (1, 2)):
                p = example()
                entity(p, "bac")["active"] = active
                path.write_text(json.dumps(p), encoding="utf-8-sig")
                result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, code, result.stderr)
                if code == 2:
                    self.assertIn("invalide", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                else:
                    self.assertEqual(json.loads(result.stdout), scene.audit(p))

    @unittest.skipUnless(shutil.which("node"), "Node.js absent")
    def test_capture_adapter_detaches_world_points_and_rejects_bad_instances(self):
        script = """
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const {capture} = await import(process.argv[1]);
const plan = JSON.parse(readFileSync(0, "utf8"));
const meta = plan.capture;
const instances = meta.entities.map(e => ({world: e.at.slice(), state: e}));
const read = e => ({...e.state, at: e.world});
const result = capture(plan, meta, instances.values(), read);
assert.deepEqual(result, plan);
assert.notEqual(result, plan);
assert.notEqual(result.capture, meta);
instances[0].world[0] += 200;
assert.deepEqual(result, plan);
for (const at of [[1], [1, Infinity], [1, NaN], [1, ,], [1e11, 0]]) {
    assert.throws(() => capture(plan, meta, instances, e => ({...e.state, at})), TypeError);
}
assert.throws(() => capture(plan, {...meta, source: "?"}, [], read), TypeError);
assert.throws(() => capture(plan, meta, instances, e => ({...e.state, active: 1})), TypeError);
process.stdout.write(JSON.stringify(result));
"""
        adapter = (SKILL / "scripts" / "capture.mjs").as_uri()
        result = subprocess.run(["node", "--input-type=module", "-e", script, adapter],
                                input=json.dumps(example()), capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(scene.audit(json.loads(result.stdout)), scene.audit(example()))


class SceneLinks(unittest.TestCase):
    def setUp(self):
        self.case = next(c for c in example("review-production.json")["cases"] if "link" in c)
        self.link = self.case["link"]
        self.inputs = {k: example(self.case[k]) for k in ("scene", "campaign", "footprint", "extensions")}
        self.reports = {k: review.TOOLS[k](data) for k, data in self.inputs.items()}

    def check_link(self, **changes):
        issues = []
        review.link_case(dict(self.link, **changes), self.inputs, self.reports, issues)
        return {(i["tool"], i["code"]) for i in issues}

    def test_production_case_and_independent_mismatches(self):
        self.assertEqual(self.check_link(), set())
        self.reports["scene"]["matches"]["écluse"]["actual"] = [0, 0]
        self.reports["footprint"]["distance"] += 4
        self.inputs["campaign"]["chapters"][0]["routes"][0]["active_s"] = None
        self.assertEqual(self.check_link(), {("scene", "PATH_ANCHOR"), ("footprint", "PATH_LENGTH"),
                                             ("campaign", "CHAPTER_TIME")})
        self.assertEqual(self.check_link(distance_tolerance=10),
                         {("scene", "PATH_ANCHOR"), ("campaign", "CHAPTER_TIME")})

    def test_bad_anchor_order_indices_units_and_route(self):
        for anchors in ({"quai": 0}, {"quai": 0, "bac": 0}, {"quai": 1, "bac": 0},
                        {"quai": False, "bac": 7}, {"quai": 0, "bac": 8}, {"quai": 0, "fantôme": 7}):
            with self.assertRaises(ValueError):
                self.check_link(anchors=anchors)
        with self.assertRaises(ValueError):
            self.check_link(campaign_route="inconnue")
        self.reports["scene"]["unit"] = "cm"
        with self.assertRaises(ValueError):
            self.check_link()
