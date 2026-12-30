# Mesurer la fenêtre d’impulsion d’un saut 2D

Utiliser cette vérification pour une plateforme, une traversée sous plafond ou une compétence de saut à vitesse horizontale fixe. Relever dans le contrôleur les dimensions de collision, l’impulsion verticale, la vitesse horizontale au décollage et la gravité. Filmer un essai à vitesse constante pour confronter la durée du vol et le sommet de l’arc au modèle.

Depuis le dossier du skill, exécuter avec Python 3.9 ou plus récent.

```sh
python scripts/jumps.py assets/jumps.json
python scripts/jumps.py assets/jumps.json --json
```

## Reproduire une difficulté accidentelle

Dans [la verrière](../assets/jumps.json), le premier saut dure une seconde et parcourt six mètres. Laisser 40 cm pour freiner sur le palier. Le dessous de la poutre est à 4,12 m. La fenêtre de départ mesure environ **161 ms**. Le personnage peut décoller lorsque le centre de ses pieds traverse l’intervalle de 2,24 à 3,20 m. Essayer de sauter à 2,72 m, puis environ 80 ms avant et après.

1. Abaisser le dessous de la poutre de 4,12 à 3,95 m. La fenêtre tombe à environ **92 ms**. Le passage est encore possible, mais plus exigeant que les 140 ms prévues pour cette mission.
2. Descendre le dessous à 3,4 m. La poutre bloque tous les départs compatibles avec la réception. Rechercher une nouvelle position du décor ou de la plateforme en conservant la vitesse du personnage.
3. Relever la poutre à 4,12 m et rejouer le saut à partir du mouvement précédent. Vérifier la réception et l’enchaînement suivant. Le témoin individuel suppose que le joueur peut se placer pour prendre son élan.

La deuxième traversée illustre une plateforme plus haute. La dernière redescend vers la gauche. Chronométrer séparément les deux sens.

## Préparer le relevé

Les coordonnées sont locales à la scène. X augmente vers la droite, Y vers le haut. Convertir les valeurs des moteurs dont l’axe vertical descend. Utiliser une même unité de longueur et des secondes, sauf pour la fenêtre de commande en millisecondes.

| Champ | Mesure |
| --- | --- |
| `name`, `unit` | Nom et unité du relevé. |
| `body` | Largeur totale `width` et hauteur `height` de la boîte de collision, centrée horizontalement sur les pieds. |
| `gravity` | Accélération verticale positive vers le bas, en unités par seconde au carré. |
| `min_window_ms` | Durée minimale d’une fenêtre continue de départ. La choisir selon la difficulté et les essais sur les périphériques visés. |
| `edge_margin` | Distance libre exigée entre le bord des pieds et le bord de l’appui, zéro par défaut. |
| `jumps` | Table non vide de sauts indépendants, identifiés par des noms uniques. |

Dans chaque saut, fournir les données suivantes.

| Champ | Interprétation |
| --- | --- |
| `takeoff` et `landing` | Appuis solides, chacun sous la forme `[x_gauche, x_droite, y_surface]`. Les bords sont toujours ordonnés de gauche à droite. Les deux appuis doivent être distincts et sans recouvrement horizontal. |
| `speed` | Vitesse horizontale constante signée. Pour aller vers la gauche, utiliser une valeur négative et placer la réception à gauche du départ. |
| `launch_speed` | Vitesse verticale positive immédiatement après impulsion. |
| `run_up` et `run_out` | Distances facultatives réservées pour prendre de la vitesse avant de sauter et s’arrêter après réception, respectivement. Elles s’ajoutent aux marges. Mesurer ces distances dans le jeu. |
| `blocks` | Table facultative de volumes solides et immobiles `[x_min, y_min, x_max, y_max]`. Inclure les poutres, rebords et obstacles qui pourraient couper la trajectoire. Contrôler séparément le sol d’élan et de freinage. |

Utiliser des coordonnées proches de la scène, de valeur absolue au plus dix millions. Les dimensions positives, vitesses absolues, gravité et seuil temporel doivent valoir au moins un millionième. Un saut vertical sans vitesse horizontale demande un essai distinct dans le moteur.

## Lire les preuves

Le calcul place les pieds à la hauteur `y(t) = y_départ + launch_speed × t − gravity × t² / 2` puis utilise l’intersection descendante avec la surface d’arrivée. La largeur du corps réduit les plages d’appui. La hauteur du corps réduit l’espace sous les obstacles. Les faces latérales des deux appuis sont solides jusqu’en bas. Le test projette chaque intervalle de collision verticale sur la plage de départ et retire les positions entraînant une pénétration. Une tangence exacte reste admise. Une seule position admissible donne une fenêtre nulle.

`jumps` renvoie pour chaque saut `apex_y`, `flight_s`, les obstacles ayant réduit la plage dans `blockers` et chaque fenêtre continue dans `windows`. Les couples `takeoff` et `landing` délimitent les positions du centre des pieds. Pour un saut à gauche, la première position temporelle est la plus grande abscisse. `window_ms` retient la plus grande fenêtre continue. `witness` suggère un départ centré et une réception. `margin_ms` donne la tolérance symétrique autour de ce départ à la vitesse considérée.

| Signal | Essai à mener |
| --- | --- |
| `HEIGHT` | Le sommet est trop bas. Vérifier impulsion, hauteur du sol et compétence disponible. |
| `SUPPORT` | Le corps, l’élan ou le freinage ne tiennent pas sur un appui. Tester la largeur utile entre les décors. |
| `RANGE` | Le joueur passe avant ou après la zone de réception. Relever les vitesses de sortie réellement tenables. |
| `COLLISION` | Tous les arcs candidats traversent au moins un obstacle ou un appui. Rejouer au ralenti, notamment lors de la montée. |
| `TIMING` | Une fenêtre existe mais sa durée est inférieure à la cible. Rejouer au clavier, à la manette et à la cadence d’image minimale visée. |

Le code 0 signifie que les fenêtres passent les seuils du modèle, 1 qu’au moins un saut reste à examiner, 2 que les entrées sont invalides. Les états individuels sont `passable`, `tight` et `impossible`. Ces résultats supposent une impulsion fixe, une accélération verticale constante et des supports statiques. Les plateformes mobiles ou traversables, la tolérance après sortie de bord, les variations de gravité, les collisions arrondies, le défilement caméra et les sauts multiples doivent être éprouvés avec le contrôleur réel.
