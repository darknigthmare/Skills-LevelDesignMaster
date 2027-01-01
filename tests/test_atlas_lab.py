"""Atelier de l’atlas sur Node, calculs locaux, provenance et interface en ligne de commande."""

import json
import math
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
LAB = SKILL / "scripts" / "atlas_lab.js"
NODE = shutil.which("node")
MODELS = {
    "duree", "cadence", "equipage", "portee", "menaces", "saut",
    "freinage", "rythme", "stocks", "atelier", "cartes", "graines",
}

# Un processus par famille de tests, y compris sous Windows où argv est limité.
HARNESS = r"""
const assert = require('node:assert/strict')
const lab = require(process.argv[2])

function patched(id, changes) {
    return {...lab.example(id).a, ...changes}
}

function checkValue(id, changes, index, expected) {
    const actual = lab.evaluate(id, patched(id, changes)).metrics[index][1]
    const context = id + ' ' + JSON.stringify(changes) + ' mesure ' + index
    assert.ok(Number.isFinite(actual) && Math.abs(actual - expected) <= 1e-10,
              context + ' attendu ' + expected + ', obtenu ' + actual)
}

function checkMetrics(id, changes, expected) {
    assert.equal(lab.evaluate(id, patched(id, changes)).metrics.length, expected.length)
    expected.forEach((value, i) => checkValue(id, changes, i, value))
}

function checkError(id, changes) {
    const fields = patched(id, changes)
    assert.throws(() => lab.evaluate(id, fields),
                  err => err.constructor === Error && err.message.length > 0,
                  id + ' aurait dû refuser ' + JSON.stringify(changes))
}
"""


@unittest.skipUnless(NODE, "Node.js indisponible")
class AtlasLabTests(unittest.TestCase):
    def node(self, *args, script=None, status=0):
        result = subprocess.run(
            [NODE, *args], input=script, capture_output=True, encoding="utf-8", timeout=20
        )
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        if status:
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr.strip())
            self.assertNotIn("    at ", result.stderr)
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout

    def js(self, body):
        return self.node("-", LAB, script=HARNESS + body)

    def test_list_examples_and_corpus_links(self):
        corpus = json.loads((SKILL / "assets" / "corpus.json").read_text(encoding="utf-8"))
        games = {game["id"] for game in corpus["games"]}
        topics = {topic["id"]: set(topic["games"]) for topic in corpus["topics"]}
        models = json.loads(self.node(LAB, "--liste"))
        self.assertIsInstance(models, list)
        self.assertCountEqual([model["id"] for model in models], MODELS)
        reports = json.loads(self.js("""
            console.log(JSON.stringify(lab.models.map(model => {
                const pair = lab.example(model.id)
                const copy = lab.example(model.id)
                const report = lab.compare(pair)
                assert.deepEqual(pair, copy)
                for (const [k] of model.fields) {
                    if (Array.isArray(pair.a[k])) pair.a[k].push(12345)
                }
                assert.deepEqual(lab.example(model.id), copy)
                return {pair: copy, report}
            })))
        """))
        self.assertEqual(len(reports), len(models))
        for model, result in zip(models, reports):
            with self.subTest(model=model["id"]):
                pair, report = result["pair"], result["report"]
                self.assertIn(model["topic"], topics)
                self.assertEqual(len(model["games"]), 2)
                self.assertEqual(len(set(model["games"])), 2)
                self.assertLessEqual(set(model["games"]), games & topics[model["topic"]])
                for key in ("id", "title", "topic", "games"):
                    self.assertEqual(report[key], model[key])
                self.assertTrue(model["formula"].strip())
                self.assertEqual(pair["id"], model["id"])
                self.assertEqual((pair["version"], pair["source"], pair["contexte"]), (1, "exemple", ""))
                self.assertEqual(report["source"], "exemple")
                labels = []
                fields = model["fields"]
                self.assertTrue(fields)
                for side in ("a", "b"):
                    self.assertCountEqual(pair[side], [field[0] for field in fields])
                for key, label, kind, low, a, b in fields:
                    self.assertIn(kind, {"int", "num", "ints", "nums"})
                    self.assertEqual((pair["a"][key], pair["b"][key]), (a, b))
                    for value in (a, b):
                        self.assertEqual(isinstance(value, list), kind.endswith("s"))
                        items = value if isinstance(value, list) else [value]
                        self.assertTrue(1 <= len(items) <= 1000)
                        for item in items:
                            allowed = (int,) if kind.startswith("int") else (int, float)
                            self.assertIn(type(item), allowed)
                            self.assertTrue(math.isfinite(item) and low <= item and abs(item) <= 1e9)
                    if a != b:
                        labels.append(label)
                self.assertTrue(labels)
                self.assertEqual(report["changed"], labels)
                a, b, delta = report["a"]["metrics"], report["b"]["metrics"], report["deltas"]
                self.assertTrue(3 <= len(a) <= 6)
                self.assertEqual(len(a), len(b))
                self.assertEqual(len(a), len(delta))
                for left, right, diff in zip(a, b, delta):
                    self.assertEqual(left[::2], right[::2])
                    self.assertEqual(left[::2], diff[::2])
                    self.assertTrue(all(math.isfinite(x[1]) for x in (left, right, diff)))
                    self.assertAlmostEqual(diff[1], right[1] - left[1])
                    if left[2] == "%":
                        self.assertTrue(all(0 <= x[1] <= 100 for x in (left, right)))
                for side in ("a", "b"):
                    self.assertTrue(report[side]["advice"].strip())

    def test_duration_and_pacing(self):
        self.js("""
            // Un détour facultatif et une attente ne rallongent pas le jeu actif minimal.
            checkMetrics('duree', {}, [225, 320, 255, 135, 95, 100 * 225 / 255])
            checkMetrics('duree', {commun: [30, 20], routes: [20, 10], attente: 20, cible: 60},
                         [60, 70, 80, 0, 10, 75])
            checkMetrics('duree', {commun: [0], routes: [0], attente: 0}, [0, 0, 0, 360, 0, 0])
            checkError('duree', {cible: 0})
            checkError('duree', {routes: []})
            checkError('duree', {attente: -1})

            // Seuls les écarts internes comptent pour la lecture. Les deux extrémités
            // comptent pour une pause et les seuils exacts restent admissibles.
            checkMetrics('cadence', {}, [7.2, 3, 1, 26, 1])
            checkMetrics('cadence', {temps: [0.1, 0.3], fin: 0.5, lecture: 0.2, pause: 0.2},
                         [240, 0, 0.2, 0.2, 0])
            checkMetrics('cadence', {temps: [0, 0, 4, 16], fin: 16}, [15, 1, 0, 12, 0])
            checkMetrics('cadence', {temps: [15, 20], fin: 40}, [3, 0, 5, 20, 2])
            checkError('cadence', {temps: [1]})
            checkError('cadence', {temps: [5, 4]})
            checkError('cadence', {temps: [0, 51]})
            checkError('cadence', {lecture: 0})
            checkError('cadence', {pause: 3})
        """)

    def test_crew_and_reach(self):
        self.js("""
            // Intervalles imbriqués ou contigus, rôle oublié, attente égale à la limite.
            checkMetrics('equipage', {}, [100 * 140 / 240, 60, 1, 0, 55])
            checkMetrics('equipage', {taille: 2, fin: 10, limite: 10,
                         roles: [1, 1, 1], debut: [5, 0, 1], sortie: [10, 5, 3]},
                         [50, 10, 0, 1, 10])
            checkMetrics('equipage', {roles: [1], debut: [0], sortie: [0]}, [0, 80, 3, 3, 0])
            checkMetrics('equipage', {taille: 1, fin: 20, limite: 8,
                         roles: [1, 1], debut: [2, 12], sortie: [4, 15]}, [25, 8, 0, 0, 0])
            checkError('equipage', {roles: [1]})
            checkError('equipage', {taille: 2})
            checkError('equipage', {taille: 129})
            checkError('equipage', {fin: 74})
            checkError('equipage', {roles: [1], debut: [3], sortie: [3]})
            checkError('equipage', {roles: [1], debut: [4], sortie: [3]})

            // Les distances euclidiennes restent valables de part et d’autre de l’origine.
            checkMetrics('portee', {x: [-3, 0], y: [4, 0], z: [0, -6], rayon: 5}, [1, 6, -1, 50])
            checkMetrics('portee', {x: [1], y: [-2], z: [-2], rayon: 3}, [0, 3, 0, 100])
            checkMetrics('portee', {x: [0], y: [0], z: [0]}, [0, 0, 50, 100])
            checkError('portee', {x: [1]})
            checkError('portee', {rayon: 0})
        """)

    def test_action_and_movement(self):
        self.js("""
            checkValue('menaces', {}, 0, 3)
            checkValue('menaces', {}, 1, 2)
            checkValue('menaces', {}, 2, 1)
            checkValue('menaces', {}, 3, 0)
            checkValue('menaces', {rest: 1}, 4, 1)
            checkValue('menaces', {actors: [1, 2, 1], starts: [1, 4, 2], ends: [3, 5, 4], cap: 1}, 0, 1)
            checkValue('menaces', {actors: [1, 2, 3], starts: [0, 0, 0], ends: [2, 4, 5], cap: 1}, 2, 4)
            checkValue('menaces', {actors: [3, 1, 2], starts: [10, 1, 4], ends: [12, 2, 6], rest: 2}, 3, 2)
            checkValue('menaces', {actors: [3, 1, 2], starts: [10, 1, 4], ends: [12, 2, 6], rest: 2}, 4, 6)
            checkValue('menaces', {actors: [1, 2], starts: [0, 0.3], ends: [0.1, 0.4], rest: 0.2}, 3, 1)
            checkError('menaces', {actors: [1]})
            checkError('menaces', {starts: [1], ends: [1], actors: [4]})
            checkError('menaces', {starts: [2], ends: [1], actors: [4]})

            checkValue('saut', {}, 0, 2)
            checkValue('saut', {}, 2, 0.75)
            checkValue('saut', {}, 4, -0.5)
            checkValue('saut', {gap: 4}, 4, 0.5)
            checkValue('saut', {gap: 2}, 4, -0.5)
            checkValue('saut', {height: 2, gap: 3}, 5, 1)
            checkValue('saut', {height: 3, gap: 3}, 5, 0)
            checkValue('saut', {height: -6, gap: 8}, 3, 9)
            checkValue('saut', {height: -6, gap: 8}, 5, 1)
            checkError('saut', {gravity: 0})
            checkError('saut', {width: 0})

            checkValue('freinage', {}, 0, 24)
            checkValue('freinage', {}, 1, 56.25)
            checkValue('freinage', {}, 2, 80.25)
            checkValue('freinage', {}, 3, -12.25)
            checkValue('freinage', {sight: 80.25}, 4, 54)
            checkValue('freinage', {sight: 12}, 4, 108)
            checkValue('freinage', {sight: 66, decel: 6}, 4, 3.6 * Math.sqrt(396))
            checkValue('freinage', {target: 108}, 2, 0)
            checkValue('freinage', {target: 0, reaction: 0}, 2, 75)
            checkError('freinage', {decel: 0})
            checkError('freinage', {target: 109})

            checkValue('rythme', {errors: [-30, -10, 0, 40], latency: 10, offset: 10}, 0, 75)
            checkValue('rythme', {errors: [-30, -10, 0, 40], latency: 10, offset: 10}, 1, 100)
            checkValue('rythme', {errors: [-30, -10, 0, 40], latency: 10, offset: 10}, 2, 10)
            checkValue('rythme', {errors: [-30, -10, 0, 40], latency: 10, offset: 10}, 3, 0)
            checkValue('rythme', {errors: [-31, 41], latency: 0}, 4, 1)
            checkValue('rythme', {errors: [-31, 41], latency: 0}, 5, 1)
            checkValue('rythme', {errors: [-50, -40], latency: 0, offset: -20}, 1, 100)
            checkValue('rythme', {errors: [5], latency: 10, offset: 60}, 1, 0)
            checkError('rythme', {errors: []})
        """)

    def test_production_cards_and_seeds(self):
        self.js("""
            // Une place libre au mauvais poste ne compense pas une réserve inaccessible.
            checkValue('stocks', {}, 0, 18)
            checkValue('stocks', {}, 1, 2)
            checkValue('stocks', {}, 2, 6)
            checkValue('stocks', {}, 3, 6)
            checkValue('stocks', {}, 4, 1)
            checkValue('stocks', {places: [2, 2, 2]}, 4, 0)
            checkValue('stocks', {places: [0, 1, 5]}, 5, 2)
            checkValue('stocks', {cadence: 0}, 2, 0)
            checkValue('stocks', {cadence: 10, delai: 60, marge: 0}, 1, 1)
            checkValue('stocks', {cadence: 10, delai: 60, marge: 1}, 2, 6)
            checkError('stocks', {places: [2, 2]})
            checkError('stocks', {capacite: 0})

            // Le volume produit se retrouve entre consommation et stocks aux deux extrémités.
            checkValue('atelier', {}, 1, 10)
            checkValue('atelier', {}, 3, 50)
            checkValue('atelier', {}, 4, 80)
            checkValue('atelier', {transport: 16}, 2, 150)
            checkValue('atelier', {transport: 16}, 4, 20)
            checkValue('atelier', {transport: 16}, 5, 10)
            checkValue('atelier', {production: 2.5, duree: 0.5}, 2, 1.25)
            checkValue('atelier', {production: 10}, 3, 50)
            checkValue('atelier', {transport: 0}, 3, 150)
            checkValue('atelier', {demande: 0}, 5, 100)
            checkError('atelier', {duree: 0})

            // Les blocages interrompent les séries et restent dans le dénominateur.
            checkValue('cartes', {}, 2, 3)
            checkValue('cartes', {}, 3, 50)
            checkValue('cartes', {}, 4, 3)
            checkValue('cartes', {}, 5, 2)
            checkValue('cartes', {legaux: [1, 0, 2, 1], distincts: [1, 0, 1, 1]}, 1, 1)
            checkValue('cartes', {legaux: [1, 0, 2, 1], distincts: [1, 0, 1, 1]}, 3, 75)
            checkValue('cartes', {legaux: [1, 0, 2, 1], distincts: [1, 0, 1, 1]}, 4, 2)
            checkValue('cartes', {legaux: [0], distincts: [0]}, 3, 0)
            checkValue('cartes', {legaux: [2], distincts: [1]}, 3, 100)
            checkError('cartes', {distincts: [1, 2]})
            checkError('cartes', {legaux: [1], distincts: [2]})
            checkError('cartes', {legaux: [1], distincts: [0]})
            checkError('cartes', {legaux: [0], distincts: [1]})

            // Médiane paire, médiane impaire, cible incluse et série sans réussite.
            checkValue('graines', {}, 0, 1)
            checkValue('graines', {}, 1, 1)
            checkValue('graines', {}, 2, 80)
            checkValue('graines', {}, 3, 135)
            checkValue('graines', {}, 4, 210)
            checkValue('graines', {}, 5, 60)
            checkValue('graines', {trajets: [125, 0, 50, 100]}, 3, 100)
            checkValue('graines', {trajets: [125, 0, 50, 100]}, 5, 50)
            checkValue('graines', {trajets: [150.5, 0]}, 3, 150.5)
            checkValue('graines', {trajets: [0, 0]}, 0, 2)
            checkValue('graines', {trajets: [0, 0]}, 3, 0)
            checkValue('graines', {trajets: [0, 0]}, 5, 0)
            checkError('graines', {trajets: [100]})
            checkError('graines', {cible: 0})
        """)

    def test_numeric_and_list_boundaries(self):
        self.js("""
            checkValue('duree', {commun: Array(1000).fill(1), routes: [0]}, 0, 1000)
            checkValue('duree', {commun: [1e9], routes: [0]}, 0, 1e9)
            checkValue('rythme', {errors: [-1e9], latency: 0}, 2, -1e9)
            for (const bad of [null, 1, '1', [], [null], ['2'], [false], [[1]],
                               [NaN], [Infinity], [-1], [1e9 + 1], Array(1001).fill(1)]) {
                checkError('duree', {commun: bad})
            }
            for (const bad of [true, null, '1', [1], NaN, Infinity, -0.5]) {
                checkError('duree', {attente: bad})
            }
            checkError('rythme', {errors: [-1e9 - 1]})
            checkError('menaces', {cap: 1.5})
            checkError('menaces', {actors: [0, 1, 1, 2, 1.5]})
            checkError('duree', {inconnu: 0})
            const fields = lab.example('duree').a
            delete fields.attente
            assert.throws(() => lab.evaluate('duree', fields), /Paramètres/)
        """)

    def test_provenance_and_comparison(self):
        self.js("""
            const pair = lab.example('saut')
            for (const source of ['exemple', 'estimation', 'simulation', 'jeu']) {
                const contexte = 'Épreuve 1, versions A et B, dix essais sur manette.'
                const report = lab.compare({...pair, source, contexte})
                assert.equal(report.source, source)
                assert.equal(report.contexte, contexte)
            }
            const same = lab.compare({...pair, b: pair.a})
            assert.deepEqual(same.changed, [])
            assert.ok(same.deltas.every(d => d[1] === 0))
            const one = lab.compare(pair)
            const many = lab.compare({...pair, b: {...pair.b, vx: 5}})
            assert.equal(one.changed.length, 1)
            assert.equal(many.changed.length, 2)
            assert.equal(new Set([same.note, one.note, many.note]).size, 3)

            assert.equal(lab.compare({...pair, contexte: 'x'.repeat(500)}).contexte.length, 500)
            for (const bad of [{version: 2}, {source: 'mesure'}, {contexte: 42},
                               {source: 'jeu', contexte: '  '}, {contexte: 'x'.repeat(501)},
                               {id: 'inconnu'}, {extra: 1}]) {
                assert.throws(() => lab.compare({...pair, ...bad}))
            }
            for (const bad of [null, [], {}, {a: pair.a, b: pair.b}]) {
                assert.throws(() => lab.compare(bad))
            }
            assert.throws(() => lab.compare({...pair, a: null}), /Variante A/)
            assert.throws(() => lab.compare({...pair, b: {...pair.b, gravity: 0}}), /Variante B/)
        """)

    def test_cli_export_and_read_utf8_with_bom(self):
        pair = json.loads(self.node(LAB, "--exemple", "duree"))
        self.assertEqual(pair["source"], "exemple")
        self.assertEqual((pair["version"], pair["id"]), (1, "duree"))
        pair.update(source="jeu", contexte="Quai est, versions 1 et 2, trois traversées.")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "épreuve de durée.json"
            path.write_text(json.dumps(pair, ensure_ascii=False), encoding="utf-8-sig")
            result = json.loads(self.node(LAB, path))
        self.assertEqual(result["source"], "jeu")
        self.assertEqual(result["contexte"], pair["contexte"])
        self.assertEqual(result["deltas"][0][1], 135)
        self.assertEqual(result["deltas"][3][1], -135)

    def test_cli_invalid_arguments_and_files(self):
        for args in ((), ("--exemple",), ("--inconnu",), ("--liste", "saut"), ("--exemple", "inconnu")):
            with self.subTest(args=args):
                self.assertIn("--liste", self.node(LAB, *args, status=2))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "paire.json"
            self.node(LAB, path, status=2)
            self.node(LAB, folder, status=2)
            path.write_bytes(b'{"id":')
            self.node(LAB, path, status=2)
            path.write_bytes(b" " * 1_000_001)
            self.assertIn("1 Mo", self.node(LAB, path, status=2))
            pair = json.loads(self.node(LAB, "--exemple", "cadence"))
            pair["b"]["temps"] = [5, 4]
            path.write_text(json.dumps(pair), encoding="utf-8")
            self.assertIn("Variante B", self.node(LAB, path, status=2))


if __name__ == "__main__":
    unittest.main()
