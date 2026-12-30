"""Présenter les mesures de jeu, les écarts et les corrections candidates."""

from review_html import e, fmt, table


def duration(seconds):
    if seconds is None or seconds == int(seconds):
        return fmt(seconds)
    return f"{seconds:.3f}".rstrip("0").replace(".", ",") + " s"


def screen(frame, name):
    w, h = frame["size"]
    colors = {"decor": "#9db4b4", "enemy": "#f28863", "actor": "#86b6fc", "cue": "#67e7bd", "hud": "#debc73"}
    out = [f'<svg viewBox="0 0 {w} {h}" style="width:auto;max-height:300px;max-width:100%" '
           f'role="img" aria-label="Emprises sur la vue {e(name)}">']
    for obj in reversed(frame["layers"]):
        x, y, a, b = obj["rect"]
        out.append(f'<rect x="{x}" y="{y}" width="{a-x}" height="{b-y}" fill="{colors[obj["kind"]]}" '
                   f'stroke="#14343c" stroke-width="1"><title>{e(obj["id"])}</title></rect>')
    return "".join(out) + "</svg>"


def details(key, data, row):
    if key == "sessions":
        source = "Simulation" if data["source"] == "synthetic" else "En jeu selon le relevé"
        out = f"<p>{source} • {e(data['build'])} • fins observées {data['completed']} sur {len(data['runs'])}.</p>"
        out += table(("Essai", "Principal", "Détours", "Reprises", "Hors jeu", "Total"),
                     [(s["id"], *(duration(s[k]) for k in ("main_s", "optional_s", "replay_s", "nonplay_s", "elapsed_s")))
                      for s in data["runs"]])
        out += "<details><summary>Actions principales et plus longs intervalles</summary>"
        out += table(("Essai", "Actions", "Cibles", "Sans action", "Plus longue série identique"),
                     [(s["row"]["id"], len(s["actions"]), s["distinct"], duration(s["longest_gap_ms"]/1000),
                       str(s["chain"]["count"])+" × "+s["chain"]["target"] if s["chain"] else "—")
                      for s in data["attempts"]])
        rows = [(s["row"]["id"], c["zone"], c["verb"], c["target"], duration(c["start_ms"]/1000),
                 duration(c["end_ms"]/1000)) for s in data["attempts"] if (c := s["chain"]) and c["count"] > 1]
        if rows:
            out += table(("Essai", "Zone", "Commande", "Cible", "Début", "Fin"), rows)
        return out + "</details>"
    if key == "benchmarks":
        b = data["band"]
        label = "Simulation" if data["provenance"] == "synthetic" else "Relevé de jeu déclaré"
        out = f"<p>{label} • {e(data['context'])}.</p>"
        if b:
            out += (f"<p>Durée médiane de référence • {duration(b['reference_s'])}. Intervalle retenu de "
                    f"{duration(b['low_s'])} à {duration(b['high_s'])}. Niveau étudié à {b['ratio_pct']:.1f} % de la référence.</p>")
            if b["floor_s"]:
                out += f"<p>Plancher pour la fin la plus rapide • {duration(b['floor_s'])}.</p>"
        else:
            out += "<p>Références ou effectifs insuffisants pour établir la fourchette.</p>"
        return out + table(("Niveau", "Fins", "Médiane", "Fin la plus rapide", "Reprises et temps hors jeu"),
                           [(s["level"], f"{s['completed']}/{s['attempts']}", duration(s["median_s"]),
                             duration(s["shortest_s"]), duration(s["overhead_s"])) for s in [data["candidate"]]+data["references"]])
    if key == "objectives":
        p = data["proposal"]
        out = (f"<p>Déplacements à tester • {p['moves']}. Coût • {p['cost']}.</p>" if p else
               "<p>Aucune disposition conforme aux intervalles sur toutes les routes.</p>")
        def gap(value):
            return "—" if value is None else f"{value/1000:g} s"
        return out + table(("Objectif", "Actuel", "Proposé", *data["routes"]),
                           [(a["goal"], a["site"] or "—", b["site"] if p and b["site"] else "—",
                             *(gap(a["gaps_ms"][k])+" → "+gap(b["gaps_ms"][k]) if p else gap(a["gaps_ms"][k])
                               for k in data["routes"]))
                            for a, b in zip(data["current"], p["layout"] if p else data["current"])])
    if key == "framing":
        out = "<p>Les rectangles opaques modélisent le décor en gris, les adversaires en orange, les acteurs en bleu, les signaux en vert et l’interface en ocre.</p>"
        for name, f in data["frames"].items():
            out += (f"<p><b>{e(name)}</b> • emprise de {f['fill_pct']:.1f} % • adversaires visibles {f['enemies']}.</p>"
                    + screen(row["frames"][name], name))
            if f["marks"]:
                out += table(("Signal", "Part visible", "Pixels visibles", "Devant le signal"),
                             [(k, f"{v['visible_pct']:.1f} %", f"{v['area_px']:.0f}",
                               ", ".join(v["blockers"]) or "—") for k, v in f["marks"].items()])
        if data["proposal"]:
            out += "<p>Essayer de décaler hors champ • " + e(", ".join(data["proposal"]["move"])) + ".</p>"
        return out
    if key == "traffic":
        c = data["closest"]
        if not c:
            return "<p>Aucune paire de trajectoires comparable.</p>"
        out = (f"<p>{e(' et '.join(c['actors']))} • écart de {c['gap']:.3f} {e(data['unit'])} entre les bords "
               f"à {c['at_ms']/1000:.3f} s pour {c['required']:g} requis.</p>")
        p = data["proposal"]
        if p:
            out += f"<p>Départ à modifier • {e(p['actor'])} de {p['was_ms']} à {p['start_ms']} ms.</p>"
        return out
    if key == "waves":
        if not data["schedule"]:
            return "<p>Aucune répartition complète trouvée dans la recherche effectuée.</p>"
        return (f"<p>Pic de présence • {data['peak_active']} acteurs. Pic de pression • {data['peak_pressure']}.</p>" +
                table(("Vague", "Début", "Entrées et rôles", "Actifs", "Pression"),
                      [(v["id"], f"{v['start_ms']/1000:g} s",
                        " · ".join(k+" — "+", ".join(f"{n} × {role}" for role, n in values.items())
                                   for k, values in v["entries"].items()), v["active"], v["pressure"])
                       for v in data["schedule"]]))
    if key == "shifts":
        out = f"<p>États examinés • {data['states']}.</p>"
        for label, code in (("Sortie", "solution"), ("Contournement", "bypass"), ("Impasse", "trapped")):
            path = data[code]
            if path:
                out += f"<p>{label} • {path[-1]['at_ms']/1000:g} s.</p>" + table(
                    ("Monde", "Lieu", "Action", "État"), [(s["world"], s["site"], s["action"],
                                                         ", ".join(s["flags"]) or "—") for s in path])
        return out
    if key == "coop":
        if not data["solution"]:
            return "<p>Dernière étape examinée • " + e(data["blocked_at"] or "indéterminée") + ".</p>"
        return table(("Étape", "Partenaire", "Poste", "Arrivée", "Appui", "Fin commune"),
                     [(s["id"], a["actor"], a["site"], f"{a['arrival_ms']} ms", f"{a['press_ms']} ms",
                       f"{s['end_ms']} ms") for s in data["solution"]["stages"] for a in s["assignments"]])
    if key == "reach":
        out = table(("Geste", "Profil", "Faisable", "Réserve de portée"),
                    [(k, name, "Oui" if v["possible"] else "Non",
                      f"{v['reserve']:.3f} {data['unit']}" if v["possible"] else "—")
                     for k, item in data["tasks"].items() for name, v in item["profiles"].items()])
        for k, item in data["tasks"].items():
            if item["correction"]:
                out += f"<p>{e(k)} • variante à essayer pour tous les profils • {e(item['correction']['label'])}.</p>"
        return out
    if key == "rhythm":
        out = table(("Profil", "Marge supplémentaire", "Premier blocage"),
                    [(k, f"±{v['margin_ms']} ms" if v["possible"] else "—", v["blocked_at"] or "Aucun")
                     for k, v in data["profiles"].items()])
        for k, v in data["profiles"].items():
            if v["possible"]:
                out += f"<details><summary>Ordre des gestes • {e(k)}</summary>" + table(
                    ("Geste", "Main", "Appui", "Relâche"),
                    [(a["id"], "Gauche" if a["hand"] == "left" else "Droite",
                      f"{a['at_ms']} ms", f"{a['release_ms']} ms") for a in v["assignments"]]) + "</details>"
        return out
    raise ValueError(f"Contrôle inconnu • {key}")
