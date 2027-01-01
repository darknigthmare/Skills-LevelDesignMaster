"""Visualiser hors ligne la circulation des occupants et l’accès à leur mobilier."""

import json
from pathlib import Path

from audit import check


def page(decor, simulation):
    """Associer uniquement deux relevés du même plan, sans injecter de texte dans le balisage."""
    check(decor.get("feasible") is True and decor.get("complete"), "Décor non résolu")
    check(decor["grid"] == simulation["grid"] and decor["posts"] == simulation["posts"],
          "Grille ou postes différents entre le décor et les horaires")
    check(simulation["frames"] and simulation["elapsed_ticks"] == len(simulation["frames"])-1,
          "Chronologie manquante ou incomplète")
    template = Path(__file__).with_name("life_view.html").read_text(encoding="utf-8")
    data = json.dumps([decor, simulation], ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return template.replace("__LIFE_DATA__", data.replace("<", "\\u003c").replace(">", "\\u003e")
                            .replace("&", "\\u0026"))
