"""Rapports lisibles des solveurs spatiaux."""

import geometry
from review_html import e, table


def trip(path):
    if not path:
        return "—", "—", "—"
    return path["steps"], f"{path['time_ms']/1000:g} s", " → ".join(path["order"]) or "Aucune"


def details(key, r):
    if key == "blockout":
        paths = [("Normal",r["fastest"]), ("Rapide",r["rush"]), ("À couvert",r["stealth"])]
        paths.extend(("Sans "+" ↔ ".join(a["link"]),a["route"]) for a in r["alternatives"])
        text = (f"<p>{len(r['sections'])} salles • {len(r['groups'])} postes d’usage • {len(r['props'])} objets "
                f"• {len(r['enemies'])} adversaires. Une case vaut {r['cell_m']:g} m.</p>")
        text += geometry.svg(r).replace("<svg ", '<svg style="width:100%" ', 1)
        text += "<p>Départ vert, sortie blanche, chemin turquoise, objectifs jaunes, gardes rouges et mobilier ocre.</p>"
        text += table(("Trajet","Pas","Durée estimée","Objectifs","Pas exposés"),
                      [(k,*trip(v),v["exposed_steps"] if v else "—") for k,v in paths])
        if r["missing_steps"]:
            text += (f"<p>Déficit équivalent à {r['missing_steps']} pas sur les trajets mesurés. "
                     "Prévoir une décision supplémentaire et reprendre les mesures.</p>")
        return text+"<details><summary>Composition par salle</summary>"+table(
            ("Salle","Objets","Gardes","Intention"),
            [(s["label"],s["props"],s["enemies"],s["purpose"]) for s in r["sections"].values()])+"</details>"
    if key == "furniture":
        return (f"<p>{len(r['groups'])} postes • {len(r['placements'])} objets • {r['states']} essais.</p>"+
                table(("Groupe","Poste","Utilisation","Orientation du meuble"),
                      [(g["id"],g["recipe"],g["use"],str(g["yaw_deg"])+"°") for g in r["groups"]]))
    if key == "defenders":
        return (f"<p>Pression maximale • {r['peak_pressure']} pour un coût de {r['cost']}.</p>" +
                table(("Rôle","Position","Angle","Première exposition","Pas exposés"),
                      [(p["role"],p["at"],str(p["yaw_deg"])+"°",p["first_step"],len(p["visible_steps"]))
                       for p in r["placements"]]))
    if key == "lockroute":
        return table(("Trajet","Pas","Durée estimée","Objectifs"),
                     [(k,*trip(r[v])) for k,v in (("Plus rapide","fastest"),("Complet","compliant"),
                                                  ("Contournement","bypass"))])
    if key == "detours":
        current, p = r["current"], r["proposal"]
        out = ""
        if r["direct_steps"] is not None:
            out = f"<p>Sortie seule • {r['direct_steps']} pas. Supports testés • {r['tested']}.</p>"
        rows = [("Actuel",current)]
        if p:
            out += f"<p>Déplacer {e(p['goal'])} de {e(p['old'])} à {e(p['new'])}.</p>"
            rows.append(("Proposé",p["after"]))
        return out + table(("Parcours","Pas","Détour","Pas répétés","Ordre"),
                           [(k,a["steps"],a["extra_steps"],f"{a['repeat_pct']:.1f} %"," → ".join(a["order"]))
                            for k,a in rows if a])
    raise ValueError("Clé de maquette inconnue")
