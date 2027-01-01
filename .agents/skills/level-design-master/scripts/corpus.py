"""Chercher des cas de level design et générer un atlas autonome. Python 3.9+."""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
DATABASE = HERE.parent / "assets" / "corpus.json"
LABELS = {
    "conception": "Conception", "officiel": "Documentation officielle",
    "critique": "Critique", "analyse": "Analyse", "communaute": "Guide communautaire",
    "joueur": "Avis individuel",
}
FIELDS = {
    "design": "Observation", "appeal": "Plaisir possible", "art": "Composition",
    "transfer": "À expérimenter", "test": "Essai proposé", "trap": "Piège",
}


def fold(value):
    plain = unicodedata.normalize("NFKD", value.casefold().replace("œ", "oe"))
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in plain if not unicodedata.combining(c))))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def validate(db):
    check(db["version"] == 1, "Version inconnue du corpus")
    ids = set()
    for game in db["games"]:
        key = game["id"]
        check(key not in ids and re.fullmatch("[a-z0-9-]+", key), f"Identifiant ambigu {key}")
        ids.add(key)
        check(type(game["year"]) is int and 1950 <= game["year"] <= 2100, key)
        for field in ("game", "scene", *FIELDS):
            check(isinstance(game[field], str) and game[field].strip(), f"{key} / {field}")
        check(game["genres"] and all(re.fullmatch("[a-z0-9-]+", g) for g in game["genres"]), key)
        urls = set()
        check(game["sources"], f"Source absente pour {key}")
        for src in game["sources"]:
            url = src["url"]
            link = urlsplit(url)
            check(link.scheme == "https" and link.hostname and not link.username
                  and not re.search(r"\s", url) and url not in urls, f"Lien invalide ou répété pour {key}")
            check(src["type"] in LABELS and src["by"].strip() and src["note"].strip(), key)
            urls.add(url)
    check(ids, "Corpus vide")
    if "aliases" in db:
        check(set(db["aliases"]) == {f["id"] for f in db["families"]}
              and all(isinstance(s, str) and s.strip() for s in db["aliases"].values()),
              "Vocabulaire de recherche incomplet")
    for section in ("families", "topics"):
        covered, keys = set(), set()
        for item in db[section]:
            key, refs = item["id"], item["games"]
            check(key not in keys and item["title"].strip(), f"Sélection ambiguë {key}")
            keys.add(key)
            check(len(set(refs)) == len(refs) >= 2 and ids.issuperset(refs), f"Références invalides dans {key}")
            covered.update(refs)
            if section == "topics":
                check(all(item[k].strip() for k in ("signal", "action", "test")), key)
                check(item["tools"] and all(re.fullmatch("[a-z]+", t) for t in item["tools"]), key)
        check(covered == ids, f"Fiches isolées dans {section} : {sorted(ids - covered)}")
    return db


def read():
    return validate(json.loads(DATABASE.read_text(encoding="utf-8")))


def lookup(items, key):
    if not key:
        return None
    names = [(x, (x["id"], x.get("game", x.get("title")))) for x in items]
    for item, fields in names:
        if fold(key) in map(fold, fields):
            return item
    found = [i for i, fields in names if fold(key) and any(fold(key) in fold(x) for x in fields)]
    check(len(found) == 1, f"Référence inconnue ou ambiguë « {key} ». Voir --liste.")
    return found[0]


def select(db, family=None, topic=None, genre=None, source=None, query="", games=()):
    if genre:
        check(any(fold(genre) == fold(t) for g in db["games"] for t in g["genres"]),
              f"Genre inconnu « {genre} ». Voir --liste.")
    by_id = {g["id"]: g for g in db["games"]}
    order = topic or family
    candidates = [by_id[i] for i in order["games"]] if order else db["games"]
    if games:
        candidates = [lookup(db["games"], name) for name in games]
        check(len({g["id"] for g in candidates}) == len(games), "Jeu répété")
    result = []
    for g in candidates:
        if any(c and g["id"] not in c["games"] for c in (family, topic)):
            continue
        if genre and fold(genre) not in map(fold, g["genres"]):
            continue
        if source and not any(s["type"] == source for s in g["sources"]):
            continue
        if query:
            synonyms = [db.get("aliases", {}).get(f["id"], "") for f in db["families"] if g["id"] in f["games"]]
            body = fold(" ".join([g["game"], str(g["year"]), g["scene"], *g["genres"], *synonyms, *(g[k] for k in FIELDS),
                                  *(s["note"] for s in g["sources"])]))
            if not fold(query) or not all(w in body for w in fold(query).split()):
                continue
        result.append(g)
    return result


def cross(db, first, second, topic=None):
    """Un cas par famille. Préférer un cas transversal puis une perspective distincte."""
    check(first["id"] != second["id"], "Choisir deux familles différentes.")
    by_id = {g["id"]: g for g in db["games"]}
    preferred = set(topic["games"]) if topic else set()
    common = set(first["games"]).intersection(second["games"])
    # Les égalités suivent l’ordre éditorial du corpus. Examiner la paire dans son ensemble.
    pairs = ((a, b) for a in first["games"] for b in second["games"] if a != b)
    a, b = max(pairs, key=lambda p: (
        sum(k in preferred for k in p), p[0] in preferred, any(k in common for k in p),
        p[0] in common, p[1] not in common))
    return [by_id[a], by_id[b]], {
        "families": [first["id"], second["id"]], "shared": [k for k in (a, b) if k in common],
        "outside_topic": [k for k in (a, b) if topic and k not in preferred],
    }


def html(db, projects=None):
    """Les noms de projets facultatifs restent dans l’export privé."""
    validate(db)
    if projects:
        ids = {x["id"] for x in db["games"]}
        for p in projects:
            check(ids.issuperset(p["cases"]), "Projet lié à une fiche absente")
    plans = json.loads((HERE.parent / "assets" / "atlas-plans.json").read_text(encoding="utf-8"))
    data = json.dumps(dict(db, labels=LABELS, projects=projects or [], plans=plans), ensure_ascii=False)
    template = (HERE / "corpus_view.html").read_text(encoding="utf-8")
    check(template.count("@@CORPUS@@") == 1, "Gabarit incomplet")
    for token, name in (("@@LAB@@", "atlas_lab.js"), ("@@CONTROLS@@", "atlas_controls.js"),
                        ("@@ROUTES@@", "atlas_routes.js"), ("@@EDITOR@@", "atlas_editor.js")):
        code = (HERE / name).read_text(encoding="utf-8")
        check(template.count(token) == 1 and "</script" not in code.lower(), "Module HTML invalide")
        template = template.replace(token, code)
    return template.replace("@@CORPUS@@", data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"))


def catalogue(db):
    return {
        "familles": {c["id"]: c["title"] for c in db["families"]},
        "problemes": {c["id"]: c["title"] for c in db["topics"]},
        "genres": sorted({tag for game in db["games"] for tag in game["genres"]}),
        "jeux": [g["game"] for g in db["games"]],
        "sources": LABELS,
    }


def describe(items, topic):
    lines = ["Les interprétations sont à tester. Un avis individuel ne mesure pas un consensus."]
    if topic:
        lines.extend([topic["title"], topic["signal"], topic.get("duo", ""), topic["action"], topic["test"],
                      "Outils associés  ·  " + ", ".join(t + ".py" for t in topic["tools"])])
    for g in items:
        lines.extend(["", f"## {g['game']} ({g['year']}) — {g['scene']}"])
        lines.extend(f"{label}  ·  {g[k]}" for k, label in FIELDS.items())
        lines.extend(f"- {LABELS[s['type']]} · {s['by']} — {s['note']} {s['url']}" for s in g["sources"])
    if len(items) >= 2:
        lines.extend(["", "Comparer les deux premiers cas. Identifier un mécanisme pertinent et une incompatibilité.",
                      "Dans le projet, modifier une seule variable puis comparer la situation initiale à la variante.",
                      "Citer la scène, le protocole, le résultat et les limites. Signaler toute mesure encore absente."])
    return "\n".join(lines)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--famille")
    cli.add_argument("--croiser", nargs=2, metavar=("FAMILLE_A", "FAMILLE_B"),
                     help="Proposer un duo de deux familles, avec priorité facultative au problème")
    cli.add_argument("--probleme")
    cli.add_argument("--genre")
    cli.add_argument("--source", choices=LABELS)
    cli.add_argument("--cherche", default="")
    cli.add_argument("--jeu", action="append", default=[], help="Titre ou identifiant, option répétable")
    cli.add_argument("--limite", type=int, help="Nombre maximum, 4 par défaut pour le texte, sans limite en JSON")
    cli.add_argument("--json", action="store_true", help="Exporter la sélection structurée sur stdout")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--liste", action="store_true", help="Lister les filtres et les jeux en JSON")
    mode.add_argument("--html", type=Path, help="Créer un atlas complet hors ligne dans un nouveau fichier")
    a = cli.parse_args(argv)
    try:
        db = read()
        if a.html or a.liste:
            check(not any((a.famille, a.probleme, a.genre, a.source, a.cherche, a.jeu, a.json,
                           a.croiser, a.limite is not None)), "--html et --liste portent sur le corpus complet. Retirer les filtres.")
            if a.liste:
                print(json.dumps(catalogue(db), indent=2, ensure_ascii=False))
            else:
                check(a.html.suffix.lower() == ".html", "Choisir un nouveau fichier .html")
                page = html(db)
                with a.html.open("x", encoding="utf-8", newline="\n") as out:
                    out.write(page)
                print(a.html)
            return 0
        check(a.limite is None or a.limite > 0, "Limite positive attendue")
        topic = lookup(db["topics"], a.probleme)
        if a.croiser:
            check(not any((a.famille, a.jeu, a.genre, a.source, a.cherche, a.limite)),
                  "--croiser accepte seulement --probleme et --json en complément.")
            left, right = [lookup(db["families"], v) for v in a.croiser]
            check(left and right, "Indiquer les deux familles.")
            pair, info = cross(db, left, right, topic)
            if a.json:
                print(json.dumps(dict(total=2, topic=topic, games=pair, cross=info), ensure_ascii=False, indent=2))
            else:
                print(left["title"], " × ", right["title"])
                for g in pair:
                    suffix = " (piste complémentaire hors diagnostic)" if g["id"] in info["outside_topic"] else ""
                    print(g["game"] + (" · commun aux deux familles" if g["id"] in info["shared"] else "") + suffix)
                print(describe(pair, topic))
            return 0
        family = lookup(db["families"], a.famille)
        results = select(db, family, topic, a.genre, a.source, a.cherche, a.jeu)
        limit = a.limite if a.limite else (len(results) if a.json or a.jeu else 4)
        shown = results[:limit]
        if a.json:
            print(json.dumps(dict(total=len(results), topic=topic, games=shown), ensure_ascii=False, indent=2))
        elif results:
            print(f"{len(shown)} / {len(results)} fiches")
            print(describe(shown, topic))
        else:
            print("Aucun cas pour cette combinaison. Élargir les filtres.", file=sys.stderr)
        return 0 if results else 1
    except (OSError, ValueError, TypeError, KeyError) as err:
        cli.error(str(err))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
