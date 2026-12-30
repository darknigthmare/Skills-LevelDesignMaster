"""Tableaux de production et tracé autonome. Aucune ressource distante."""

from review_html import e, fmt, table


def draw(data):
    path = data["path"]
    if len(path) > 5000 or len(path[0]) != 2:
        return "<p>Tracé complet conservé dans le rapport JSON.</p>"
    points = path + list(data["decisions"].values())
    left, top = (min(a[i] for a in points) for i in range(2))
    w = max(a[0] for a in points)-left
    h = max(a[1] for a in points)-top
    scale = min(462/w if w else float("inf"), 242/h if h else float("inf"))

    def xy(p):
        return 250+(p[0]-left-w/2)*scale, 140+(p[1]-top-h/2)*scale

    coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in map(xy, path))
    out = ('<svg viewBox="0 0 500 280" role="img" aria-label="Tracé du parcours avec décisions numérotées">'
           f'<polyline points="{coords}" stroke="#78e4c2" stroke-width="5" stroke-linejoin="round" fill="none"/>')
    for p in (path[0], path[-1]):
        x, y = xy(p)
        out += f'<rect x="{x-6:.2f}" y="{y-6:.2f}" width="12" height="12" fill="#eafffb"/>'
    for i, (name, p) in enumerate(data["decisions"].items(), 1):
        x, y = xy(p)
        out += (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="11" fill="#ffbd75"><title>{e(name)}</title></circle>'
                f'<text x="{x:.2f}" y="{y+4:.2f}" text-anchor="middle" fill="#12323a" font-size="12">{i}</text>')
    return out + "</svg><p>" + " · ".join(f"{i}. {e(k)}" for i, k in enumerate(data["decisions"], 1)) + "</p>"


def details(key, data):
    if key == "extensions":
        p = data["proposal"]
        out = (f"<p>{data['tested']} combinaisons étudiées, {data['feasible']} dans les limites du plan "
               "avant application du budget.</p>")
        rows = [("Actuel", data["before"])]
        if p:
            out += (f"<p>Sélection • {e(', '.join(p['chosen']) or 'conserver le plan')}. "
                    f"Coût de {p['cost']} pour {data['budget']} disponibles.</p>")
            rows.append(("Proposé", p["after"]))
        out += table(("Version", "Longueur", "Découverte", "Direct", "Actions deux fois plus rapides"),
                     [(title, "—" if m["distance"] is None else f"{m['distance']:g} {data['unit']}",
                       fmt(m["main_s"]), fmt(m["rush_s"]), fmt(m["half_s"])) for title, m in rows])
        if p:
            plan = p["plan"]
            edges = {(a["from"], a["to"]): a for a in plan["edges"]}
            out += "<details><summary>Parcours retenu et conséquences</summary>" + table(
                ("Lieu", "Action", "Conséquence"),
                [(b, edges[a, b].get("action", "—"), plan["nodes"][b].get("beat", "—"))
                 for a, b in zip(plan["main"], plan["main"][1:])]) + "</details>"
        return out
    if key == "footprint":
        return (f"<p>{data['distance']:.1f} {e(data['unit'])} parcourus dans {data['cells']} cellules. "
                f"Part parcourue dans des cellules déjà quittées • {data['revisit_pct']:.1f} %. "
                f"Éloignement maximal • {data['extent']:.1f} {e(data['unit'])}.</p>" + draw(data))
    if key == "scene":
        source = "Capture simulée" if data["source"] == "synthetic" else "Capture déclarée en jeu"
        out = f"<p>{source} • {e(data['build'])} • {e(data['scene'])} • {e(data['phase'])}.</p>"
        if data["span"]:
            out += f"<p>Étendue des deux repères les plus éloignés • {data['span']['pct']:.1f} % du plan.</p>"
        out += table(("Rôle", "Chargés", "Actifs"),
                     [(k, v["loaded"], v["active"]) for k, v in data["roles"].items()])
        if data["matches"]:
            out += "<details><summary>Positions des repères communs</summary>" + table(
                ("Repère", "Prévu", "Chargé", "Écart"),
                [(k, v["expected"], v["actual"], f"{v['error']:.3g} {data['unit']}") for k, v in
                 data["matches"].items()]) + "</details>"
        return out
    if key == "campaign":
        out = (f"<p>{data['chapters']} chapitres. Parcours chiffrés • {data['complete']}. "
               f"Durées à compléter sur {data['pending']} parcours. Annexes exclues • {data['side']}.</p>")
        if data["shortest"]:
            out += table(("Branche", "Missions", "Temps actif"),
                         [(label, " → ".join(data[k]["route"]), fmt(data[k]["s"]))
                          for label, k in (("Courte", "shortest"), ("Longue", "longest"))])
        if data["gaps"]:
            out += table(("Missions sans durée", "Temps connu", "Moyenne à viser sur le reste"),
                         [(g["missing"], fmt(g["fixed_s"]),
                           f"{fmt(g['min_average_s'])} à {fmt(g['max_average_s'])}"
                           if g["min_average_s"] <= g["max_average_s"] else "Hors budget") for g in data["gaps"]])
        return out
    if key == "cover":
        return table(("Approche", "Itinéraire", "Trajet", "Exposition maximale", "Total exposé"),
                     [(title, " → ".join(v["path"]), f"{v['travel_ms']} ms", f"{v['peak_ms']} ms",
                       f"{v['exposed_ms']} ms") if v else (title, "Indisponible", "—", "—", "—")
                      for title, v in (("Rapide", data["fastest"]), ("Protégée", data["route"]))])
    if key == "patrols":
        s = data["solution"]
        if not s:
            return "<p>Aucune fenêtre de passage commune dans l’intervalle étudié.</p>"
        return (f"<p>Départ à {s['start_ms']} ms. Marge de ±{data['max_margin_ms']} ms. "
                f"Attente cumulée de {s['wait_ms']} ms pour {data['active_ms']} ms de mouvement.</p>" +
                table(("Zone", "Attente", "Entrée", "Sortie"), [(v["zone"], f"{v['wait_ms']} ms",
                     f"{v['entry_ms']} ms", f"{v['end_ms']} ms") for v in s["steps"]]))
    if key == "streaming":
        return (f"<p>Pic mémoire de {data['peak']['mib']} Mio à {data['peak']['at_ms']/1000:.2f} s. "
                f"Rechargements • {data['reloads']}.</p>" +
                table(("Zone", "Entrée", "Retard", "Anticipation suggérée"), [
                    (v["zone"], f"{v['entry_ms']/1000:.2f} s", f"{v['late_ms']:.1f} ms",
                     f"{data['loads'][v['load_index']]['suggested_lead_m']} m") for v in data["visits"]]))
    if key == "gates":
        status = "Tour à revoir" if data["lap_ms"] is None else f"Tour de {data['lap_ms']/1000:.3f} s"
        return (f"<p>{status}. Franchissements dans le bon sens • {e(' → '.join(data['observed']) or 'aucun')}.</p>" +
                table(("Secteur", "Longueur", "Minimum", "Chrono"),
                      [(v["start"]+" → "+v["end"], f"{v['distance']:.2f} {data['unit']}",
                        f"{v['min_leg']} {data['unit']}", f"{v['duration_ms']/1000:.3f} s") for v in data["legs"]]))
    if key == "parcels":
        out = f"<p>{data['buildable_cells']} cases constructibles. Positions testées • {data['states']}.</p>"
        if data["layout"]:
            out += table(("Bâtiment", "Phase", "Position", "Rotation", "Entrées"),
                         [(k, "Initiale" if v["stage"] == "build" else "Extension", v["at"],
                           f"{v['rotation']}°", v["entrances"]) for k, v in data["layout"]["buildings"].items()])
        else:
            out += "<p>Aucune implantation complète trouvée.</p>"
        return out
    if key == "cardturns":
        out = (f"<p>Cartes abordables au départ • {e(', '.join(data['first']['affordable']) or 'aucune')}. "
               f"Jouables • {e(', '.join(data['first']['legal']) or 'aucune')}.</p>")
        witness = data["solution"] or data["failure"]
        if witness:
            out += "<p>" + ("Exemple gagnant" if data["solution"] else "Essai interrompu") + "</p>"
            out += table(("Tour", "Cartes jouées", "Mana restant"),
                         [(v["turn"], " → ".join(a["card"] for a in v["plays"]) or "Aucune",
                           v["end"]["mana"]) for v in witness])
        return out
    raise ValueError(f"Contrôle de production inconnu • {key}")
