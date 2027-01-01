# Construire un secteur à plusieurs étages

L’[exemple Estuaire](../assets/storeys.json) relie les pompes d’une station maritime à sa tour de commande. Il distingue le parcours du technicien, le trajet court de la maintenance et la manutention d’un véhicule. Les dimensions proposées illustrent des gabarits de jeu. Pour un lieu réel, reprendre les mesures du projet et conserver les coordonnées d’origine.

```sh
python scripts/storeys.py assets/storeys.json
python scripts/storeys.py assets/storeys.json --json
```

## Vérifier l’import Blender

Après la génération de [l’atelier](estuaire.md), lancer Blender 5 avec les voies de sortie libres. La première commande importe `etages.obj` avec les propriétaires et les gabarits de `storeys.json`. La seconde importe la grille et ses marqueurs. Le convertisseur compare la position et la taille de chaque boîte après le passage de Y vertical à Z vertical, avec une tolérance d’un millimètre. La scène est statique.

```sh
blender --background --factory-startup --python-exit-code 1 --python scripts/blender_layout.py -- essai-estuaire Etages.blend
blender --background --factory-startup --python-exit-code 1 --python scripts/blender_layout.py -- essai-estuaire/secteur Ecluse.blend
```

## Relier les plateaux

- L’unité est le mètre. Les coordonnées suivent X vers la droite, Y vers le haut et Z vers le bas du plan. `levels` associe à chaque plateau son altitude `y`, éventuellement négative, et sa hauteur libre `clear_m`. Deux pièces peuvent occuper les mêmes coordonnées horizontales si leurs hauteurs, dalle comprise, sont disjointes.
- Donner aux `rooms` un `level` et un `rect` mondial [X minimum, Z minimum, X maximum, Z maximum]. Les limites sont les faces intérieures. Le générateur construit la dalle de 15 cm sous les pieds, des murs extérieurs de 8 cm, des baies et des linteaux. Le toit reste ouvert pour permettre l’inspection. La hauteur libre est contrôlée même sans toit visible.
- Dans `links`, choisir deux salles `a` et `b`. Leurs faces doivent se faire vis-à-vis, séparées d’au moins 16 cm. Le raccord avance en ligne droite suivant X ou Z. `via` fixe la coordonnée mondiale sur l’autre axe. Avec une liaison suivant X et `via` égal à 3, le centre du passage garde Z égal à 3. La largeur `width_m` doit tenir sur les deux façades. `height_m` désigne la hauteur libre de l’ouverture.
- Employer `kind` égal à `walk` pour une passerelle horizontale ou à `secret` pour un chemin découvert uniquement par les profils disposant de `secret: true`. `open_s` ajoute éventuellement le temps d’ouverture de la porte à chaque traversée.
- Employer `stairs` avec `steps` marches. Le dénivelé divisé par le nombre de marches fixe la contremarche. L’écart entre les salles divisé par ce nombre fixe le giron. Le générateur produit les marches et contrôle aussi le dégagement de la tête au passage sous le premier linteau. Ici, la liaison `secours` franchit 4 m en 24 marches sur une projection horizontale de 8 m.
- Employer `lift` avec `speed_mps` vertical et éventuellement `wait_s` pour l’attente estimée. Le passager entre sur un côté et ressort en face à l’autre étage. La cabine couvre la longueur du raccord entre les deux seuils de 8 cm. Les deux salles doivent donc être décalées horizontalement. À l’export, la plateforme est au palier bas. Les calculs autorisent un appel dans les deux sens.
- Utiliser des paliers intermédiaires pour un escalier en retour. Pour les plateaux superposés, réserver une bande latérale aux liaisons verticales et décaler les paliers afin de libérer l’emprise de la cage sur toute sa hauteur. Ajouter une autre circulation ou un monte-charge si le gabarit d’une mission l’exige.

Les cellules libres des salles et les emprises des raccords sont vérifiées par boîtes, avec une enveloppe conservatrice de la volée entière. Une liaison passant sous un escalier peut demander des paliers plus précis. Vérifier également l’épaisseur des parois voisines dans le moteur.

## Mesurer les gabarits à l’échelle réelle

Pour chaque meuble de `props`, préciser `room`, le centre au sol `at` en [X, Z] et `size_m` en [largeur, hauteur, profondeur]. Prendre les dimensions du volume réellement chargé, après conversion des unités et application de l’échelle. Une caisse tournée en travers doit fournir son emprise orientée dans les axes du bâtiment. Tout élément au sol est traité comme plein.

Dans `profiles`, définir `start` et `exit` par identifiants de salles. Le départ et l’arrivée se situent au centre de ces pièces. Choisir `size_m` en intégrant casque, équipement, caisse portée ou véhicule chargé. Ajuster ensuite les valeurs suivantes.

| Paramètre | Mesure |
| --- | --- |
| `margin_m` | Réserve de chaque côté, au-dessus et à chaque extrémité. |
| `turn_m` | Diamètre effectif de manœuvre dans les salles. La valeur par défaut est la diagonale du gabarit horizontal. Mesurer les virages d’un véhicule dans le jeu. |
| `speed_mps` | Vitesse soutenable sur le parcours. L’ascenseur a sa propre vitesse verticale. |
| `max_step_m` et `min_tread_m` | Contremarche maximale et giron minimal franchissables. Un véhicule incapable de monter les marches prend zéro en `max_step_m`. |
| `require_outage` | Avec `true`, exiger un itinéraire complet quand tous les ascenseurs sont arrêtés. |

Sur les meubles et les profils, comparer `size_m` à une `reference_m` indépendante dans le même ordre. `tolerance_pct` vaut 2 par défaut et s’applique axe par axe. `scales` expose les écarts signés, `unverified` garde les mesures sans référence. Une référence recopiée depuis le modèle ne prouve aucune fidélité physique.

## Interpréter le résultat et corriger

Le solveur dilate les obstacles de la moitié de la largeur de manœuvre augmentée de la réserve. Il recherche dans chaque salle le plus court chemin orthogonal entre accès et centres utiles, y compris les contournements du mobilier. Chaque franchissement de porte est axial. La recherche globale minimise le temps, appels et ouvertures compris. La distance d’escalier additionne la progression horizontale et la montée marche par marche.

`routes[profil].normal` et `routes[profil].outage` donnent chacun `rooms`, `links`, le tracé mondial `path` en [X, Y, Z], `distance_m`, `time_s`, `move_s` et `wait_s`. Une valeur nulle de l’itinéraire indique une liaison impossible. Les entrées de `rejected` identifient les contraintes de largeur, hauteur, profondeur de cabine, marches, linteau, secret ou approche. `blocked_rooms` précise les salles dont un centre ou des accès sont séparés par des obstacles.

- **Inspection**. De `pompes` à `tour` via `hall`, le passage par `service` et `cabine` demande environ 41,94 s sur 60 m. La panne reporte le trajet sur `secours` et `passerelle` en 42,97 s. Réduire `secours.steps` à 10 pour provoquer une volée infranchissable et `LIFT_OUTAGE`.
- **Maintenance**. De `tour` à `vigie`, la coursive secrète économise le retour par l’atelier. Retirer la permission du profil et comparer l’itinéraire obtenu.
- **Chariot**. De `quai` à `hall`, le chargement passe par `livraison` et `atelier`. La panne interrompt cette livraison. Le profil de démonstration le tolère. Si la mission exige le transfert en panne, ajouter une autre voie de fret avant d’activer l’exigence. Réduire la largeur de `manutention` à 2,39 m pour constater `NO_ROUTE`.
- **Échelle et collisions**. Un décalage entre référence et modèle signale `SCALE_DRIFT`. `PROP_OVERLAP` et `PROP_OUTSIDE` isolent les problèmes de mobilier. `VOLUME_OVERLAP`, `PORT_OVERLAP` et `APERTURE_HEIGHT` demandent une vérification des salles, cages ou baies avant de retenir un trajet.

## Exporter une maquette OBJ

Depuis le dossier du skill, exécuter ce code Python en adaptant les noms locaux. La sortie utilise les mêmes axes que [l’export de volumes](geometrie.md).

```python
import json
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
import storeys
from audit import unique

plan = json.loads(Path("assets/storeys.json").read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
r = storeys.audit(plan)
if r["issues"]:
    raise ValueError(r["issues"])
with Path("estuaire.obj").open("x", encoding="utf-8", newline="\n") as out:
    out.write(storeys.obj(r))
```

Les identifiants de `volumes` correspondent aux objets de l’OBJ et `owner` désigne la salle, la liaison ou l’accessoire. Dans le moteur, relier les ascenseurs à leurs déclencheurs, animer les ouvertures et contrôler les obstacles mobiles. Rejouer chaque trajet avec la caméra et les collisions réelles. La simulation suppose des virages orthogonaux, un pivot sur place et une enveloppe de manœuvre. Elle ne modélise ni suspension, ni braquage continu, ni trajectoire de la tête pendant l’animation.

Limites par fichier de 16 plateaux, 64 salles, 128 liaisons, 12 profils et 200 objets. Limiter chaque salle à 20 emprises et 12 passages, chaque volée à 160 marches.
