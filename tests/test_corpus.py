"""Cohérence des fiches livrées, requêtes des agents et export autonome."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import corpus


def sample():
    # Chaque fiche après la première échoue à un seul des cinq filtres cumulés.
    games = []
    for i, name in enumerate(("Île", "Île du Nord", "Rive haute", "Rive basse", "Phare", "Port")):
        source = dict(by="Revue", type="critique" if i == 2 else "officiel",
                      note="Balisage" if i == 1 else "Marée",
                      url=f"https://example.org/cas/{i}")
        games.append(dict(id=f"jeu-{i}", game=name, year=2020, scene="Jetée",
                          genres=["course" if i == 3 else "strategie"], sources=[source],
                          design="Deux rives", appeal="Anticipation", art="Éclairage",
                          transfer="Ouvrir le pont", test="Chronométrer", trap="Détour"))
    games[0]["sources"].insert(0, dict(by="Forum", type="joueur", note="Vue sur l’île",
                                        url="https://example.org/avis"))
    family = dict(id="eau", title="Côtes", games=["jeu-2", "jeu-3", "jeu-0", "jeu-1", "jeu-4"])
    topic = dict(id="cap", title="Où aller ?", games=["jeu-5", "jeu-1", "jeu-3", "jeu-0", "jeu-2"],
                 signal="Hésitation", action="Cadrer", test="Observer", tools=["framing"])
    return dict(version=1, games=games,
                families=[family, dict(id="sol", title="Terre", games=["jeu-5", "jeu-0"])],
                topics=[topic, dict(topic, id="retour", title="Revenir", games=["jeu-4", "jeu-0"])])


class CorpusData(unittest.TestCase):
    def test_editorial_coverage(self):
        db = corpus.read()
        for g in db["games"]:
            self.assertGreaterEqual(len(g["sources"]), 2, g["id"])
            self.assertTrue(any(s["type"] in ("critique", "joueur") for s in g["sources"]), g["id"])
        for topic in db["topics"]:
            self.assertTrue(topic["duo"].strip(), topic["id"])
        self.assertIn("factorio", [g["id"] for g in corpus.select(db, query="city builder")])

    def test_cross_selection(self):
        data = corpus.read()
        first = corpus.lookup(data["families"], "cartes")
        second = corpus.lookup(data["families"], "tirs")
        selection, info = corpus.cross(data, first, second, corpus.lookup(data["topics"], "choix"))
        self.assertEqual(selection[0]["id"], "neon-white")
        self.assertIn(selection[0]["id"], info["shared"])
        self.assertNotEqual(selection[0]["id"], selection[1]["id"])
        self.assertFalse(info["outside_topic"])
        with self.assertRaises(ValueError):
            corpus.cross(data, first, first)
        unique, other = corpus.cross(data, first, second, dict(games=["marvel-snap"]))
        self.assertEqual(unique[0]["id"], "marvel-snap")
        self.assertEqual(other["outside_topic"], [unique[1]["id"]])

    def test_cross_cli(self):
        args = ["--croiser", "tirs", "cartes"]
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(corpus.main(args + ["--json"]), 0)
        result = json.loads(out.getvalue())
        self.assertEqual(result["cross"]["families"], ["tirs", "cartes"])
        self.assertEqual(len(result["games"]), 2)
        for extra in (["--limite", "1"], ["--genre", "fps"], ["--jeu", "Hades"]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as caught:
                corpus.main(args + extra)
            self.assertEqual(caught.exception.code, 2)

    def test_published_index_and_tools(self):
        db = corpus.read()
        ids = {g["id"] for g in db["games"]}
        for section in ("families", "topics"):
            self.assertEqual({key for item in db[section] for key in item["games"]}, ids)
        for section in ("games", "topics", "families"):
            for item in db[section]:
                with self.subTest(section=section, key=item["id"]):
                    for term in (item["id"], item.get("game", item.get("title"))):
                        self.assertEqual(corpus.lookup(db[section], term), item)
        for item in db["topics"]:
            for tool in item["tools"]:
                with self.subTest(topic=item["id"], tool=tool):
                    self.assertTrue((SKILL / "scripts" / (tool + ".py")).is_file())
        for g in db["games"]:
            with self.subTest(game=g["id"]):
                self.assertEqual(len(set(g["genres"])), len(g["genres"]))
                self.assertTrue(any(s["type"] != "joueur" for s in g["sources"]))

    def test_reject_invalid_entries(self):
        for path, value in (
            (("version",), 42), (("games",), []),
            (("games", 0, "id"), "jeu-1"), (("games", 0, "id"), "../cas"),
            (("games", 0, "year"), True), (("games", 0, "year"), 1949),
            (("games", 0, "genres"), []), (("games", 0, "genres"), ["deux mots"]),
            (("games", 0, "test"), "  "), (("games", 0, "sources"), []),
            (("games", 0, "sources", 0, "type"), "rumeur"),
            (("games", 0, "sources", 0, "note"), " "),
            (("families", 0, "id"), "sol"), (("families", 0, "games"), ["jeu-0", "inconnu"]),
            (("topics", 0, "tools"), ["../outil"]), (("topics", 0, "signal"), ""),
        ):
            db = node = sample()
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                corpus.validate(db)

    def test_invalid_or_repeated_links(self):
        for url in ("http://example.org", "https:///page", "https://example.org/a b",
                    "https://user@example.org", "javascript:alert(1)", "https://example.org/cas/0"):
            db = sample()
            db["games"][0]["sources"][0]["url"] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                corpus.validate(db)

    def test_both_indexes_require_complete_distinct_references(self):
        for section in ("families", "topics"):
            for replacement in (["jeu-0"], ["jeu-0", "jeu-0"], ["jeu-0", "jeu-1"]):
                db = sample()
                db[section][1]["games"] = replacement
                with self.subTest(section=section, refs=replacement), self.assertRaises(ValueError):
                    corpus.validate(db)


class Filters(unittest.TestCase):
    def setUp(self):
        self.db = corpus.validate(sample())
        self.family = self.db["families"][0]
        self.topic = self.db["topics"][0]

    def ids(self, **filters):
        return [g["id"] for g in corpus.select(self.db, **filters)]

    def test_fold_and_lookup(self):
        self.assertEqual(corpus.fold("  L’ŒIL — JEte\u0301e / 3D "), "l oeil jetee 3d")
        games = self.db["games"]
        self.assertEqual(corpus.lookup(games, "ILE"), games[0])
        self.assertEqual(corpus.lookup(games, "du nord"), games[1])
        for name in ("Rive", "inconnu", "!!!"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                corpus.lookup(games, name)
        with self.assertRaises(ValueError):
            self.ids(games=["jeu-0", "île"])
        with self.assertRaises(ValueError):
            self.ids(genre="strat")

    def test_order_and_intersections(self):
        self.assertEqual(self.ids(family=self.family), self.family["games"])
        self.assertEqual(self.ids(topic=self.topic, family=self.family),
                         ["jeu-1", "jeu-3", "jeu-0", "jeu-2"])
        self.assertEqual(self.ids(games=["haute", "ÎLE", "Phare", "Port", "Nord"],
                                  topic=self.topic, family=self.family),
                         ["jeu-2", "jeu-0", "jeu-1"])
        self.assertEqual(self.db, sample())

    def test_query_across_fields_and_sources(self):
        filters = dict(family=self.family, topic=self.topic, genre="Stratégie",
                       source="officiel", query="MAREE pont, éclairage jeTeE")
        self.assertEqual(self.ids(**filters), ["jeu-0"])
        for i, key in enumerate(("query", "source", "genre", "topic", "family"), 1):
            with self.subTest(removed=key):
                subset = {k: v for k, v in filters.items() if k != key}
                self.assertCountEqual(self.ids(**subset), ["jeu-0", f"jeu-{i}"])
        self.assertEqual(self.ids(source="joueur"), ["jeu-0"])
        self.assertEqual(self.ids(query="maree balisage"), [])


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.db = sample()

    def cli(self, *args, status=0):
        out, err = StringIO(), StringIO()
        with patch.object(corpus, "read", return_value=self.db), redirect_stdout(out), redirect_stderr(err):
            try:
                result = corpus.main(list(args))
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, status, (args, err.getvalue()))
        if status == 2:
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue().strip())
        if status == 0:
            self.assertEqual(err.getvalue(), "")
        return out.getvalue(), err.getvalue()

    def test_real_catalogue_from_another_directory(self):
        with TemporaryDirectory() as tmp:
            run = subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / "corpus.py"), "--liste"],
                                 cwd=tmp, encoding="utf-8", capture_output=True, check=True)
        index = json.loads(run.stdout)
        db = corpus.read()
        self.assertEqual(index["jeux"], [g["game"] for g in db["games"]])
        self.assertEqual(index["genres"], sorted({t for g in db["games"] for t in g["genres"]}))
        self.assertEqual(index["familles"], {f["id"]: f["title"] for f in db["families"]})
        self.assertEqual(index["problemes"], {t["id"]: t["title"] for t in db["topics"]})
        self.assertEqual(index["sources"], corpus.LABELS)

    def test_json_total_limit_and_requested_order(self):
        self.assertEqual(json.loads(self.cli("--json")[0])["games"], self.db["games"])
        text, _ = self.cli("--json", "--probleme", "OU ALLER", "--famille", "cotes",
                           "--jeu", "Phare", "--jeu", "Nord", "--jeu", "Île", "--limite", "1")
        self.assertEqual(json.loads(text), dict(total=2, games=[self.db["games"][1]],
                                                topic=self.db["topics"][0]))

    def test_text_default_limit_and_evidence(self):
        text, _ = self.cli()
        self.assertEqual(text.count("## "), 4)
        text, _ = self.cli("--probleme", "cap", "--source", "officiel", "--genre", "strategie",
                           "--cherche", "marée", "--jeu", "Île")
        self.assertIn("framing.py", text)
        self.assertIn("Avis individuel", text)
        for source in self.db["games"][0]["sources"]:
            self.assertIn(source["url"], text)
        self.assertEqual(text.count("## "), 1)

    def test_no_match_is_not_an_invalid_query(self):
        for args in (("--genre", "course", "--source", "joueur"), ("--cherche", "!!!")):
            with self.subTest(args=args):
                out, err = self.cli(*args, status=1)
                self.assertEqual(out, "")
                self.assertIn("Aucun cas", err)
                out, err = self.cli(*args, "--json", status=1)
                self.assertEqual(err, "")
                self.assertEqual(json.loads(out), dict(total=0, games=[], topic=None))

    def test_invalid_arguments(self):
        for args in (("--limite", "0"), ("--limite", "-1"), ("--limite", "abc"),
                     ("--source", "inconnue"), ("--genre", "fictif"), ("--famille", "fictive"),
                     ("--probleme", "inconnu"), ("--jeu", "rive"), ("--jeu", "Île", "--jeu", "jeu-0"),
                     ("--liste", "--jeu", "port"), ("--liste", "--json"), ("--liste", "--html", "x.html")):
            with self.subTest(args=args):
                self.cli(*args, status=2)

    def test_missing_or_damaged_database(self):
        with TemporaryDirectory() as tmp, patch.object(corpus, "DATABASE", Path(tmp) / "corpus.json"):
            for contents in (None, "{", "{}"):
                if contents is not None:
                    corpus.DATABASE.write_text(contents, encoding="utf-8")
                out, err = StringIO(), StringIO()
                with self.subTest(contents=contents), redirect_stdout(out), redirect_stderr(err):
                    with self.assertRaises(SystemExit) as caught:
                        corpus.main(["--json"])
                    self.assertEqual(caught.exception.code, 2)
                    self.assertEqual(out.getvalue(), "")
                    self.assertTrue(err.getvalue().strip())

    def test_private_export_is_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Atlas privé.html"
            for args in (("--html", str(path), "--genre", "course"), ("--html", str(path.with_suffix(".txt")))):
                self.cli(*args, status=2)
            self.assertEqual(list(path.parent.iterdir()), [])
            self.cli("--html", str(path))
            self.assertEqual(path.read_text(encoding="utf-8"), corpus.html(self.db))
            path.write_bytes(b"contenu personnel")
            self.cli("--html", str(path), status=2)
            self.assertEqual(path.read_bytes(), b"contenu personnel")


class Atlas(unittest.TestCase):
    def test_html_safe_round_trip_and_private_projects(self):
        template = (SKILL / "scripts" / "corpus_view.html").read_text(encoding="utf-8")
        for token, name in (("@@LAB@@", "atlas_lab.js"), ("@@CONTROLS@@", "atlas_controls.js"),
                            ("@@ROUTES@@", "atlas_routes.js"), ("@@EDITOR@@", "atlas_editor.js")):
            template = template.replace(token, (SKILL / "scripts" / name).read_text(encoding="utf-8"))
        prefix, suffix = template.split("@@CORPUS@@")
        self.assertRegex(prefix, r'<script\b[^>]*type="application/json"[^>]*>\s*$')
        self.assertTrue(suffix.lstrip().startswith("</script>"))
        db = sample()
        attack = '</script><img src=x onerror=alert(1)> & "É"'
        db["games"][0]["design"] = attack
        projects = [dict(name="Projet secret " + attack, cases=["jeu-0"])]
        for private in (projects, None):
            page = corpus.html(db, private)
            self.assertTrue(page.startswith(prefix) and page.endswith(suffix))
            raw = page[len(prefix):len(page)-len(suffix)]
            self.assertNotRegex(raw, r"[<>&]")
            self.assertNotIn("<img src=x", page)
            plans = json.loads((SKILL / "assets" / "atlas-plans.json").read_text(encoding="utf-8"))
            self.assertEqual(json.loads(raw), dict(db, labels=corpus.LABELS, projects=private or [], plans=plans))
            self.assertEqual("Projet secret" in page, bool(private))

    def test_dangling_project_and_damaged_template(self):
        with self.assertRaises(ValueError):
            corpus.html(sample(), [dict(name="Test", cases=["jeu-0", "inconnu"])])
        for template in ("", "@@CORPUS@@@@CORPUS@@"):
            with self.subTest(template=template), patch.object(Path, "read_text", return_value=template):
                with self.assertRaises(ValueError):
                    corpus.html(sample())


if __name__ == "__main__":
    unittest.main()
