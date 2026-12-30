# Circuits et parcours de conduite arcade

Pour une course 2D ou 3D, un défi chronométré ou une route de monde ouvert, vérifier la durée pilotée, le rythme et la lisibilité à haute vitesse. Utiliser les unités de déplacement **du jeu** et les secondes. Ce modèle est réservé à la conception de jeux.

Depuis le répertoire du skill, avec Python 3.9 ou ultérieur, essayer le [circuit fictif des écluses](../assets/racing.json).

```sh
python scripts/racing.py assets/racing.json --json
```

## Préparer une trajectoire

1. Échantillonner une ligne pilotable dans l’ordre réel des portes. En 2D, mesurer dans le monde en pixels ou tuiles en tenant compte du zoom. En 3D, suivre la longueur développée de la trajectoire, y compris les dénivelés. Refaire l’audit par classe de véhicule et pour les raccourcis autorisés.
2. Découper à chaque changement de rayon, d’adhérence, de largeur utile ou de plafond de vitesse. Scinder une longue courbe qui se resserre. Mesurer les paramètres sur le contrôleur du jeu avec ses aides et ses boosts.
3. Depuis la caméra jouable, relever le premier repère identifiable de chaque ralentissement. Mesurer la longueur de trajectoire restante jusqu’à l’entrée du secteur visé. Compter une flèche ou une porte si elle indique réellement le changement à venir. Tester les masques de décor, le trafic, les effets de vitesse et les écrans étroits.
4. Chronométrer les dépassements réussis en duel et relever la largeur balayée par les carrosseries, y compris en dérapage. Reporter les objectifs de durée et de dépassement propres à ce mode.

## Contrat JSON

Chaque valeur physique est un nombre fini strictement positif, sauf les champs signalés qui acceptent zéro. Les champs inconnus sont refusés.

| Champ du plan | Sens |
|---|---|
| `name`, `loop` | Nom et booléen. `true` calcule un tour lancé. `false` calcule un trajet à sens unique. |
| `entry_speed` | Vitesse de départ imposée au trajet uniquement, zéro admis. |
| `finish` | Objet facultatif réservé au trajet. `speed_cap` est la vitesse maximale à la ligne et `sight` la distance d’annonce. Zéro admis pour les deux. Omettre pour franchir librement la ligne. |
| `accel`, `brake`, `lateral_accel` | Accélération, intensité de freinage et capacité latérale de référence en unités/s². |
| `reaction_s` | Délai de réaction à l’annonce en secondes, zéro admis. |
| `vehicle_width`, `clearance` | Largeur du véhicule et marge entre voisins et contre chaque bord. Marge nulle admise. |
| `min_lap_s`, `max_lap_s`, `min_pass_s` | Objectifs facultatifs. Durée minimale, maximale et plus longue fenêtre continue de dépassement à garantir en secondes. |
| `sectors` | Liste ordonnée non vide. Les secteurs sont décrits ci-dessous. |

Chaque secteur contient un `id` textuel unique, sa `length`, sa `width` minimale dégagée, son `speed_cap` en unités/s et sa `sight` à l’entrée. Mettre `sight` à zéro sans annonce. L’outil limite cette distance au trajet déjà parcouru ou à un tour complet. Une annonce n’est requise que si le profil calculé impose un freinage.

Trois réglages facultatifs affinent chaque secteur.

- `radius` indique le rayon de courbure. `grip` multiplie la capacité latérale sur ce virage, avec 1 par défaut. Le plafond effectif est le plus faible entre `speed_cap` et la racine carrée de `radius × lateral_accel × grip`.
- `accel` remplace l’accélération locale, par exemple sur une bande de boost. Augmenter aussi le plafond si le contrôleur l’autorise.
- `overtake` à `true` réserve la place pour deux véhicules. Il faut deux largeurs et trois marges. Ailleurs, il faut une largeur et deux marges. Seuls les secteurs déclarés et assez larges alimentent la fenêtre continue. Elle peut traverser la ligne en boucle et reste limitée à un tour.

## Ce que calcule l’outil

Le calcul propage les plafonds de vitesse au carré à chaque jonction, vers l’avant selon l’accélération disponible et vers l’arrière selon le freinage possible. Sur une boucle, la sortie du dernier secteur et l’entrée du premier ont la même vitesse. Chaque secteur intègre une accélération, un éventuel palier et une décélération. Une ligne droite courte peut donc rester sous son plafond. Pour estimer un premier tour arrêté, dupliquer le plan avec `loop` à `false`, `entry_speed` à 0 et une contrainte finale correspondant au passage de la ligne.

Les freinages continus sont regroupés même à cheval sur plusieurs secteurs. L’outil remonte la trajectoire pendant le freinage **et** le délai de réaction pour déterminer la distance d’annonce. La vitesse peut varier pendant ce délai.

Le profil des écluses couvre 1 324 unités en **38,18 s**. L’épingle impose 20 unités/s à l’entrée. Le freinage depuis 60 commence dans le canal, avant le pont de 62 unités. Il demande 133,33 unités et le signal doit être lisible à 169,33 unités avec les 0,6 s de réaction de cet exemple.

| Modification isolée de l’exemple | Résultat et piste de correction |
|---|---|
| `épingle.sight` à 100 | `BRAKING` car le signal arrive pendant le freinage. Reculer le repère sur le canal ou revoir l’approche. |
| `épingle.sight` à 150 | `REACTION` car le temps de perception manque. Décaler l’arche ou retirer la grue qui masque le repère. |
| `digue.width` à 5 | `WIDTH` car le duel réclame 5,5 unités. Replacer les barrières puis tester les deux lignes. |
| `min_pass_s` à 14 | `PASS` car les quais et le canal offrent ensemble environ 12,12 s. Vérifier si une autre portion peut accueillir un duel. |
| `min_lap_s` à 45 | `SHORT`. Concevoir une nouvelle séquence de choix de trajectoire puis rechronométrer. `LONG` signale le dépassement du maximum. |

Sur un trajet, `ENTRY_BRAKE` signale que la vitesse imposée au départ est incompatible avec un plafond ou une distance de décélération. Revoir la zone de départ ou l’enchaînement. Dans ce cas `lap_s` et `longest_pass_s` valent `null`, la largeur reste contrôlée.

## Résultat et limites

`audit(plan)` et le mode `--json` livrent `name`, `status`, `issues` (avec `code` et `detail`), `distance`, `lap_s`, `longest_pass_s`, le profil `sectors` et les annonces `braking`. Une `required_sight` nulle au sens JSON (`null`) indique une annonce nécessaire avant le départ ou plus d’un tour à l’avance. La commande renvoie 0 pour `within_model`, 1 pour `review`, 2 si le fichier ou le plan est invalide.

Le chrono est une estimation optimiste sur la ligne fournie, y compris lorsqu’une annonce est trop tardive. Le profil suppose un pilote connaissant le circuit, des accélérations constantes et des capacités latérales et longitudinales indépendantes. Les sauts, l’aspiration, les collisions, les changements de rapport, la pente dynamique et le comportement des adversaires restent à éprouver dans le moteur. Comparer les temps intermédiaires aux traces du jeu, puis faire rouler un débutant et deux adversaires côte à côte avant de valider la lisibilité et les occasions de dépassement.
