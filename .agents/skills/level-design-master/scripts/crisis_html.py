"""Créer une page locale de répétition des branches d’une crise."""

from hashlib import sha256
import json
from pathlib import Path

from audit import check


def page(r):
    check(isinstance(r, dict) and r.get("complete") is True and r.get("policy") == "earliest",
          "Fournir un graphe de crise complètement exploré")
    payload = {key:r[key] for key in ("name", "deadline_ms", "graph", "locations", "actions", "events", "endings")}
    text = json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    safe = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    # Identifie le scénario pour les sauvegardes locales. Leur état est reconstruit par relecture.
    version = sha256(text.encode("ascii")).hexdigest()
    template = Path(__file__).with_name("crisis_view.html").read_text(encoding="utf-8")
    return template.replace("__SCENARIO_VERSION__", version).replace("__SCENARIO_DATA__", safe)
