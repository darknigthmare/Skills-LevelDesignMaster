"""Rapport autonome sans service externe ni JavaScript."""

from html import escape
from playtests import PROFILES, SOURCES

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f2f3ed;color:#142d34;font:16px/1.5 system-ui,sans-serif}
main,header>div{max-width:1020px;margin:auto;padding:28px 4%}header{background:#102e35;color:white}
header>div{padding-block:42px}h1,h2,h3,p{margin:0}h1{font-size:clamp(2rem,5vw,3.8rem);letter-spacing:-.05em;
line-height:1.04;margin:16px 0 24px}h2{font-size:1.65rem;letter-spacing:-.04em}h3{font-size:1.12rem}
header b,small{font:700 .77rem/1.4 ui-monospace,monospace;text-transform:uppercase;letter-spacing:.08em}
header b{color:#9bedcd}header p{max-width:65ch;color:#d4e5e3}nav{display:flex;gap:12px 22px;flex-wrap:wrap;margin:0 0 20px}
a{color:#056961;text-underline-offset:4px}a:focus-visible,summary:focus-visible{outline:3px solid #d27f00}
section{background:white;margin-bottom:24px;padding:clamp(16px,3vw,34px);border:1px solid #d8deda;border-radius:16px}
section>div:first-child{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
small{color:#10665c}.alert{color:#a03920}article{border-top:1px solid #dce5e4;margin-top:18px;padding-top:15px}
p,li,td,th,h1,h2,h3,summary,a{overflow-wrap:anywhere}article p,.muted,footer{font-size:.92rem;color:#436168}
article p{margin:4px 0}main{font-variant-numeric:tabular-nums}summary{cursor:pointer;font-weight:650;color:#10665c}
details{margin-top:14px}.scroll{overflow-x:auto}table{width:100%;margin:12px 0;font-size:.92rem;border-collapse:collapse}
th,td{text-align:right;border-bottom:1px solid #e8efea;padding:7px 9px 7px 0;white-space:nowrap}td:first-child,th:first-child{text-align:left;white-space:normal;min-width:105px}
th{color:#436168;font-size:.84rem}tr:last-child td{border:0}.notes,.errors{margin-top:18px;background:#fff5da;
border-left:4px solid #e4a734;padding:10px 12px;font-size:.91rem}.errors{background:#ffede7;border-color:#c03b20}
.notes p+p,.errors p+p{margin-top:8px}.track{display:flex;overflow:hidden;border-radius:4px;background:#edf2f0;height:14px}
.track span{background:#1b8174}.track span+span{background:#77cdc0}.track span+span+span{background:#db9634}
.bar{display:grid;grid-template-columns:104px auto 110px;align-items:center;margin-top:8px;font-size:.9rem}
.bar b{text-align:right}svg{display:block;width:min(100%,560px);margin:14px 0;background:#14343c;border-radius:10px}
footer{padding-bottom:32px}@media(max-width:520px){.bar{grid-template-columns:88px auto 84px;font-size:.8rem}
th,td{font-size:.8rem}h2{font-size:1.38rem}}@media print{body{background:white}nav{display:none}header{background:white}
header,header b,header p{color:#142d34}article,.notes,.errors{break-inside:avoid}*{print-color-adjust:exact}}
"""


def e(value):
    return escape(str(value))


def fmt(sec):
    if sec is None:
        return "—"
    if 0 < sec < 1:
        return f"{sec:.2g} s"
    m, s = divmod(round(sec), 60)
    if not m:
        return f"{s} s"
    return f"{m} min {s:02d} s" if s else f"{m} min"


def count(n, word):
    return f"{n} {word}" + ("s" if n > 1 else "")


def table(headers, rows):
    head = "".join(f"<th scope='col'>{e(k)}</th>" for k in headers)
    body = "".join("<tr>" + "".join(f"<td>{e(x)}</td>" for x in line) + "</tr>" for line in rows)
    return (f"<div class='scroll'><table><thead><tr>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def chart(row, labels):
    plan = row["results"]["plan"]
    routes, target = plan["routes"], row["targets"]
    old = row.get("before", {}).get("routes", {})
    out = f"""<p>Découverte visée de {fmt(target['main_min_s'])} à {fmt(target['main_max_s'])}.
    Trajet direct minimum de {fmt(target['rush_min_s'])}.</p>"""
    if "main" in routes:
        r = routes["main"]
        bars = [("Avant", old["main"])] if "main" in old else []
        bars += [("Actuel", r)]
        ceiling = max(data["elapsed_s"] for _, data in bars) or 1
        for title, data in bars:
            parts = "".join(f"""<span style="width:{data[k]/ceiling*100:.5f}%"></span>"""
                            for k in ("travel_s", "play_s", "wait_s"))
            out += (f"<div class='bar'>{title}<div class='track' aria-hidden='true'>{parts}</div>"
                    f"<b>{fmt(data['active_s'])}</b></div>")
        out += (f"<p>Sur le parcours principal actuel, {fmt(r['travel_s'])} de trajet en vert foncé, "
                f"{fmt(r['play_s'])} d’actions en vert clair et {fmt(r['wait_s'])} d’attente en ocre. "
                "Les totaux excluent l’attente.</p>")
    out += table(("Parcours", "Avant", "Actif", "Distance", "Attente"),
                 [(label, fmt(old.get(k, {}).get("active_s")), fmt(routes[k]["active_s"]),
                   f"{routes[k]['distance']:g} {plan['unit']}", fmt(routes[k]["wait_s"]))
                  for k, label in labels.items() if k in routes])
    if "before" in row:
        diff = row["results"]["comparison"]
        if diff["resolved_codes"]:
            out += "<p>Signaux disparus du plan précédent — " + e(", ".join(diff["resolved_codes"])) + "</p>"
    if "main" in routes:
        segments = routes["main"]["segments"]
        out += "<details><summary>Déroulé et hypothèses de durée</summary>"
        out += table(("Liaison", "Trajet", "Action", "Cumul actif"),
                     [(s["from"] + " → " + s["to"], fmt(s["travel_s"]), fmt(s["play_s"]),
                       fmt(s["at_s"])) for s in segments])
        risk = plan["sensitivity"]
        out += (f"<p>Si les actions durent moitié moins longtemps, il reste "
                f"{fmt(risk['half_action_time_s'])} de jeu actif. Avec les déplacements rapides "
                f"et les actions normales, il reste {fmt(risk['fast_travel_normal_actions_s'])}.</p></details>")
    return out


def map_svg(geometry, result):
    rows = geometry["rows"]
    h, w = len(rows), len(rows[0])
    if w > 80 or h > 80:
        return "<p>Carte détaillée disponible dans les données de grille.</p>"
    cells, symbols = [], []
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                continue
            fill = "#dc9143" if ch == "X" else "#eef4ec"
            cells.append(f'<rect x="{x*28}" y="{y*28}" width="27" height="27" rx="2" fill="{fill}"/>')
            if ch not in ".X":
                symbols.append(f'<text x="{x*28+14}" y="{y*28+19}">{e(ch)}</text>')
    for key, stroke in [("legal", "#48c5ab"), ("bypass", "#ef7753")]:
        if result[key]:
            coords = " ".join(f"{28*x+14},{28*y+14}" for x, y in result[key]["path"])
            cells.append(f'<polyline points="{coords}" fill="none" stroke="{stroke}" '
                         'stroke-linecap="round" stroke-linejoin="round" stroke-width="8"/>')
    return (f'<svg viewBox="0 0 {w*28} {h*28}" role="img" aria-label="Passages sur la grille">'
            + "".join(cells) + '<g fill="#102e35" text-anchor="middle" font-weight="bold">'
            + "".join(symbols) + "</g></svg><p>De S à E, le vert suit les objectifs et le rouge "
            "signale un contournement détecté. Les accessoires bloquants sont en ocre.</p>")


def details(key, data, row, labels):
    if key == "plan":
        return chart(row, labels)
    if key == "sightlines":
        return table(("Poste", "Lisibles", "Utilisables", "Menaces directes"),
                     [(k, *(", ".join(p[v]) or "—" for v in ("readable", "usable", "exposed")))
                      for k, p in data["posts"].items()])
    if key == "world":
        out = (f"<p>Part des axes atteignant le minimum de sites, pondérée par durée — {data['coverage_pct']:.2f} %.</p>" +
               table(("Origine", "Allers-retours", "Sans retour", "Hors d’atteinte"),
                     [(n, len(o["trips_s"]), len(o["no_return"]), len(o["unreachable"]))
                      for n, o in data["origins"].items()]))
        if data["routes"]:
            out += table(("Traversée", "Itinéraire", "Plus court", "Sans nouveau site au maximum"),
                         [(n, fmt(r["time_s"]), fmt(r["fastest_s"]), fmt(r["max_gap_s"]))
                          for n, r in data["routes"].items()])
        return out
    if key == "coverage":
        return (f"<p>{data['cells']} positions praticables. Temps vers le site le plus proche. "
                "Les centiles excluent les positions sans accès.</p>" +
                table(("Groupe", "Délai", "Couverture", "Médiane", "90e centile", "Sans accès"),
                      [(n, fmt(g["within_s"]), f"{g['coverage_pct']:.2f} %", fmt(g["p50_s"]),
                        fmt(g["p90_s"]), g["unreachable"]) for n, g in data["groups"].items()]))
    if key == "supplies":
        names = {"main": "Principal", "rich": "Avec détour", "poor": "Réserve basse"}
        out = table(("Variante", "Première rupture", "Prises à ajouter"),
                    [(names[n], r["first_break"] or "Aucune",
                      r["minimum_extra"] if r["minimum_extra"] is not None else "Impossible")
                     for n, r in data["routes"].items()])
        for resource, item in data["routes"]["poor"]["resources"].items():
            for place in item["placements"]:
                out += f"<p>Réserve basse • {e(resource)} • +{place['count']} avant {e(place['stage'])}.</p>"
        return out
    if key == "scope":
        if data["issues"]:
            return "<p>Aucune fourchette ne satisfait toutes les contraintes de durée.</p>"
        low, high, unit = data["minimum"], data["maximum"], data["unit"]
        return (f"<p>Longueur calculée de {low['distance']:g} à {high['distance']:g} {e(unit)}. "
                f"Au minimum, prévoir {fmt(low['active_s'])} en découverte, {fmt(low['low_active_s'])} "
                f"avec actions écourtées et {fmt(low['rush_active_s'])} en direct.</p>" +
                table(("Phase", "Minimum", "Maximum"),
                      [(a["name"], f"{a['distance']:g} {unit}", f"{b['distance']:g} {unit}")
                       for a, b in zip(low["phases"], high["phases"])]))
    if key == "grid":
        def steps(k):
            return data[k]["steps"] if data.get(k) else "aucune issue"
        return (f"<p>Nombre de pas avec objectifs — {steps('legal')}. Portes ouvertes — {steps('optimistic')}. "
                f"{data['states']} états explorés.</p>" + map_svg(row["geometry"], data))
    if key == "population":
        return table(("Zone", "Objets de décor", "Ennemis placés", "Pic actif", "Replis libres"),
                     [(z, s["counts"].get("prop", 0), s["counts"].get("enemy", 0),
                       s["peak_enemies"], s["clear_retreats"]) for z, s in data["zones"].items()])
    if key == "encounters":
        schedule = data["schedule"]
        out = f"<p>Pic de pression de {data['peak_pressure']} selon le poids des rôles.</p>"
        if schedule:
            out += table(("Réponse possible", "Début", "Impact", "Énergie restante"),
                         [(s["answer"], f"{s['start_ms']} ms", f"{s['impact_ms']} ms",
                           s["energy_left"]) for s in schedule])
        return out
    if key == "racing":
        time = "indéterminé" if data["lap_s"] is None else f"{data['lap_s']:.2f} s"
        window = data["longest_pass_s"]
        extra = "" if window is None else f" Dépassement possible sur {window:.2f} s en continu."
        return (f"<p>{data['distance']:g} unités de piste. Temps estimé — {time}.{extra}</p>" +
                table(("Secteur", "Entrée", "Pointe", "Sortie", "Temps"),
                      [(s["id"], *(f"{s[k]:.1f} u/s" for k in ("entry_speed", "peak_speed", "exit_speed")),
                        f"{s['time_s']:.2f} s") for s in data["sectors"]]))
    if key == "economy":
        return "<p>Suite simulée — " + e(" → ".join(s["action"] for s in data["steps"]) or "aucune action") + "</p>"
    if key == "choices":
        message = {True: "Victoire garantie dans ce modèle", False: "Victoire non garantie",
                   None: "Recherche incomplète"}[data.get("guaranteed")]
        out = f"<p>{message} • {data['states']} états explorés.</p>"
        for code, text in (("solution", "Exemple gagnant"), ("trap", "Impasse"), ("defeat", "Défaite")):
            if data.get(code):
                out += f"<p>{text} — " + e(" → ".join(data[code]["actions"]) or "état initial") + "</p>"
        return out
    source = "Exemple fictif" if data["source"] == "synthetic" else "En jeu, selon la déclaration"
    out = f"<p>{source} • {e(data['build'])}</p>"
    if key == "runs":
        return out + table(("Profil", "Fins", "Abandons", "Médiane principale"),
                           [(PROFILES[g["profile"]] + " / " + SOURCES[g["source"]], g["completed"],
                             g["abandoned"], fmt(g["medians"]["main_s"] if g["medians"] else None))
                            for g in data["groups"]])
    if "matched_runs" in row:
        out += f"<p>Parties recoupées avec les relevés — {row['matched_runs']}.</p>"
    return (out + f"<p>Fins conformes au plan — {data['verified']} sur {data['completed']}.</p>"
            + table(("Partie", "Conservé", "Annulé", "Hors jeu"),
                    [(r["id"], fmt(r["progress_s"]), fmt(r["replay_s"]), fmt(r["pause_s"]))
                     for r in data["runs"]]))


def page(result, titles, routes, describe):
    demo = result["mode"] == "example"
    tag = "Données fictives" if demo else "Revue du projet"
    sections, links = [], []
    for n, row in enumerate(result["cases"], 1):
        title = e(row["id"])
        links.append(f'<a href="#cas{n}">{n:02d} {title}</a>')
        alert = bool(row["issues"])
        state = (f"<small class='alert'>{count(len(row['issues']), 'écart')}</small>" if alert
                 else "<small>Dans les bornes testées</small>")
        chunks = [f'<section id="cas{n}"><div><h2>{title}</h2>{state}</div>']
        if alert:
            messages = "".join(f"<p>{e(describe(i))}</p>" for i in row["issues"])
            chunks.append(f"""<div class="errors"><b>En priorité</b><p>{e(row["first_check"])}</p>
                           <details><summary>Voir tous les écarts</summary>{messages}</details></div>""")
        for key, data in row["results"].items():
            if key == "comparison":
                continue
            name = e(data.get("name", ""))
            title = titles[key] + (" • " + name if name and key != "traces" else "")
            chunks.append(f"<article><h3>{title}</h3>{details(key, data, row, routes)}</article>")
        if row["notes"]:
            messages = "".join(f"<p>{e(note)}</p>" for note in row["notes"])
            chunks.append(f'<div class="notes">{messages}</div>')
        sections.append("".join(chunks) + "</section>")
    name = e(result["name"])
    verdict = (count(result["issues_count"], "écart") + " à examiner"
               if result["issues_count"] else "aucun écart aux règles testées")
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>{name} • Level Design Master</title><style>{STYLE}</style></head>
<body><header><div><b>Level Design Master &nbsp; / &nbsp; {tag}</b>
<h1>{name}</h1><p>{len(sections)} cas • {verdict}.</p>
<p>Les durées des parcours sont des estimations. Les essais et leurs sources figurent séparément.</p>
</div></header><main><nav aria-label="Cas étudiés">{''.join(links)}</nav>{''.join(sections)}
<footer>Chaque contrôle porte sur les hypothèses et données fournies. Confirmer les décisions, le ressenti,
les reprises et les performances en jouant sur la plateforme cible.</footer></main></body></html>"""
