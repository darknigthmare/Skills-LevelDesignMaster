import copy
import json
from pathlib import Path
import random
import sys
import unittest
import xml.etree.ElementTree as ET

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import furniture
import geometry


def scene():
    return dict(name="Atelier", grid=["########", "#.FF...#", "D=====D#", "#......#", "########"],
                start=[0, 2], exit=[6, 2], cell_m=1.5,
                keys={"relais": dict(at=[1, 1], use_ms=400)},
                locks=[dict(at=[3, 2], needs=["relais"])],
                props=[dict(id="outil", group="a", kind="pince", at=[2, 1], cells=[[2, 1]], on="table", yaw_deg=90),
                       dict(id="table", group="a", kind="établi", at=[2, 1], cells=[[2, 1], [3, 1]], on=None, yaw_deg=0)],
                enemies=[dict(id="vigie", role="garde", yaw_deg=180, at=[5, 3])],
                fastest=dict(path=[[0, 2], [1, 2], [1, 1], [1, 2], [2, 2], [3, 2], [4, 2], [5, 2], [6, 2]]))


class Geometry(unittest.TestCase):
    def test_exact_partition(self):
        rng = random.Random(300)
        for _ in range(80):
            cells = {(x, y) for y in range(13) for x in range(17) if rng.random() < .6}
            rebuilt = []
            for a, b, c, d in geometry.rectangles(cells):
                rebuilt.extend((x, y) for x in range(a, c) for y in range(b, d))
            self.assertEqual(len(cells), len(rebuilt))
            self.assertEqual(cells, set(rebuilt))
        self.assertEqual(list(geometry.rectangles({(x, y) for x in range(80) for y in range(25)})),
                         [[0, 0, 80, 25]])

    def test_world_positions_and_compact_mesh(self):
        r = scene()
        before = copy.deepcopy(r)
        g = geometry.build(r)
        self.assertEqual(g, json.loads(json.dumps(g, allow_nan=False)))
        self.assertEqual(r, before)
        self.assertEqual(g["grid_size"], [8, 5])
        self.assertEqual(g["locks"][0]["position"], [5.25, 0, 3.75])
        self.assertEqual(g["markers"][0]["position"], [.75, 0, 3.75])
        self.assertEqual(g["markers"][-1]["yaw_deg"], 180)
        self.assertEqual(g["markers"][-1]["position"], [8.25, 0, 5.25])
        volumes = {v["prop"]: v for v in g["volumes"] if "prop" in v}
        self.assertEqual(volumes["table"]["size"], [3., .9, 1.5])
        self.assertEqual(volumes["table"]["center"], [4.5, .45, 2.25])
        self.assertAlmostEqual(volumes["outil"]["center"][1]-volumes["outil"]["size"][1]/2, .9)
        self.assertLess(len(g["volumes"]), 16)
        self.assertEqual(sum(v["size"][0]*v["size"][2] for v in g["volumes"] if v["kind"] == "floor"),
                         19*1.5*1.5)

    def test_access_separate_and_combined(self):
        r = scene()
        g = geometry.build(r)
        r["keys"]["filtre"] = dict(at=[4, 1], use_ms=40)
        r["locks"].append(dict(at=[3, 2], needs=["filtre", "relais"]))
        self.assertEqual(geometry.build(r)["locks"][0]["needs"], ["filtre", "relais"])
        r["locks"].clear()
        self.assertEqual(geometry.obj(g), geometry.obj(geometry.build(r)))

    def test_exterior_trim_and_unassigned_furniture(self):
        r = dict(name="A", cell_m=.4, grid=["##########", "####.F####", "####..####", "##########"],
                 start=[4, 1], exit=[5, 2])
        g = geometry.build(r)
        self.assertEqual(sum(v["kind"] == "prop" for v in g["volumes"]), 1)
        for box in g["volumes"]:
            self.assertGreaterEqual(box["center"][0]-box["size"][0]/2, 1.2-1e-9)
            self.assertLessEqual(box["center"][0]+box["size"][0]/2, 2.8+1e-9)

    def test_closed_outward_faces(self):
        g = geometry.build(scene())
        vertices, faces, objects = [], [], 0
        for line in geometry.obj(g).splitlines():
            tag, *parts = line.split()
            if tag == "v":
                vertices.append(list(map(float, parts)))
            if tag == "o":
                objects += 1
            if tag == "f":
                face = [int(v)-1 for v in parts]
                self.assertEqual(len(set(face)), 4)
                self.assertTrue(all(8*(objects-1) <= i < len(vertices) for i in face))
                faces.append(face)
                a, b, c, _ = [vertices[i] for i in face]
                u = [x-y for x, y in zip(b, a)]
                v = [x-y for x, y in zip(c, a)]
                cross = [u[i-2]*v[i-1] - u[i-1]*v[i-2] for i in range(3)]
                center = g["volumes"][objects-1]["center"]
                self.assertGreater(sum((x-y)*n for x, y, n in zip(a, center, cross)), 0)
        self.assertEqual(objects, len(g["volumes"]))
        self.assertEqual(len(vertices), 8*objects)
        self.assertEqual(len(faces), 6*objects)
        edges = [(x, y) for face in faces for x, y in zip(face, face[1:]+face[:1])]
        self.assertEqual(set(edges), {(y, x) for x, y in edges})
        self.assertEqual(len(edges), len(set(edges)))

    def test_svg_escaping_and_route(self):
        r = scene()
        bad = '"><script>alert(1)</script> & </title>\x01'
        r["name"] = bad
        r["keys"][bad] = r["keys"].pop("relais")
        r["locks"][0]["needs"] = [bad]
        r["enemies"][0]["role"] = bad
        r["props"][0]["id"] = bad
        image = geometry.svg(r)
        self.assertIn("&lt;script&gt;", image)
        self.assertNotIn("<script>", image)
        self.assertNotIn("script", geometry.obj(geometry.build(r)))
        root = ET.fromstring(image)
        self.assertEqual(root.attrib["viewBox"], "0 0 8 5")
        self.assertEqual(len(root.findall(".//{*}polyline")), 1)
        self.assertIn("rotate(180)", image)
        r["fastest"] = None
        self.assertNotIn("polyline", geometry.svg(r))

    def test_invalid_inputs(self):
        for change in (lambda r: r.update(cell_m=float("nan")), lambda r: r.update(cell_m=True),
                       lambda r: r["props"][0].update(on="outil"), lambda r: r["props"][0].update(at=[1, 3]),
                       lambda r: r["enemies"][0].update(yaw_deg="0"),
                       lambda r: r["locks"][0].update(needs=["pas de clé"]),
                       lambda r: r["fastest"].update(path=[[0, 2], [1, "X"]])):
            r = scene()
            change(r)
            with self.assertRaises(ValueError):
                geometry.svg(r)

    def test_generated_props(self):
        r = furniture.audit(json.loads((SKILL/"assets/furniture.json").read_text(encoding="utf-8")))
        r.update(start=[0, 5], exit=[14, 5], cell_m=.8, props=r["placements"])
        g = geometry.build(r)
        self.assertEqual(len(r["placements"]), len(g["props"]))
        self.assertTrue(any(item["on"] for item in g["props"]))
        ET.fromstring(geometry.svg(r))
