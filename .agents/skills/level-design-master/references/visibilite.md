# Contrôler ce que le joueur peut voir et activer

Tester les vues au départ, à la sortie d’un abri, devant chaque commande et aux changements de direction. Cette vérification sur coordonnées distingue un détail visible, un objectif lisible, une interaction à portée et une exposition au tir. Elle ne lit aucune scène du moteur.

Depuis la racine du skill, conserver `scripts/audit.py` et `scripts/population.py` à côté du script. Python 3.9 ou plus récent suffit.

```sh
python scripts/sightlines.py assets/sightlines.json
python scripts/sightlines.py mes-postes.json --json
```

Dans [le poste des pompes](../assets/sightlines.json), la cloison cache la vanne et protège l’abri des tirs. Le phare dépasse au-dessus. La pompe est lisible depuis l’abri mais sa commande devient accessible à la console. Le feu rouge peut être perçu dès 0 s, la première exposition relevée survient à 6 s. Dans une copie du fichier, enlever la cloison révèle deux objectifs, expose le départ et supprime le délai d’alerte.

## Exemple 2D à reproduire

```json
{
  "name": "Levier derrière la vitre",
  "unit": "tuile",
  "dimensions": 2,
  "max_readable": 1,
  "max_usable": 1,
  "posts": {
    "seuil": {
      "at": [0, 0], "facing": [1, 0], "fov_deg": 90, "range": 8,
      "must_see": ["levier"], "must_use": ["levier"]
    }
  },
  "targets": {
    "levier": {"kind": "objective", "points": [[2, 0]], "use": {"at": [2, 0], "range": 2}}
  },
  "blocks": {
    "vitre": {"box": [[1, -1], [1.1, 1]], "channels": ["use", "fire"]}
  }
}
```

Le levier se trouve exactement à portée. Le rayon visuel traverse la vitre, le rayon d’action est bloqué. Le rapport signale `NO_USE`. Si le joueur doit se déplacer derrière la vitre, transférer l’exigence `must_use` au poste correspondant et contrôler le chemin dans la grille. Si la commande doit fonctionner depuis le seuil, déplacer la poignée de ce côté et conserver la vitre.

## Relever les positions et les règles

Employer une unité commune pour les coordonnées et distances. Fixer `dimensions` à 2 ou 3 et conserver le même ordre des axes partout. Dans l’exemple 3D, le troisième axe représente la hauteur. Exporter aussi des variantes accroupi, debout, porte ouverte et porte fermée quand elles modifient la situation.

| Champ | Mesure |
| --- | --- |
| `posts` | Un objet par position et orientation à tester. `at` place l’œil, `facing` donne un vecteur directeur non nul, `fov_deg` l’ouverture totale du cône en degrés entre 0 exclu et 360 inclus, `range` la portée visuelle. |
| `hand`, `hit` | Dans chaque poste, origine du geste et point vulnérable du corps. Les deux reviennent à `at` si omis. En troisième personne, séparer explicitement caméra, main et buste. |
| `must_see`, `must_hide`, `must_use` | Listes facultatives de cibles par poste. Exiger respectivement une lecture, une dissimulation totale ou une interaction possible. Appliquer `must_hide` à tous les angles en amont d’une révélation. |
| `safe` | Mettre à `true` pour interdire toute ligne de tir déclarée vers ce poste, notamment au départ. |
| `max_readable`, `max_usable` | Deux entiers globaux limitant le nombre d’objectifs lisibles et activables à chaque poste. Les choisir selon la séquence de décisions. Une salle de commandes peut autoriser plusieurs actions groupées. |
| `blocks` | Objet de boîtes alignées sur les axes. Pour chaque obstacle, `box` contient le coin minimal et le coin maximal. `channels` sélectionne les rayons bloqués parmi `sight`, `use`, `fire`. Par défaut, les trois sont bloqués. Employer {} sans obstacle. |

Chaque entrée de `targets` exige `kind` et `points`. Les valeurs de `kind` sont `objective`, `landmark` et `signal`. Seuls les objectifs comptent dans les plafonds. Placer les points sur les éléments significatifs de la cible, par exemple la silhouette d’une pompe, son voyant et son symbole.

1. Un seul point dans le cône, à portée et sans obstacle suffit à révéler une cible. La vérification inclut les limites du cône et de portée.
2. Pour rendre la cible lisible, exiger `min_points` points visibles, un par défaut. `read_range` peut limiter cette lecture à une distance plus courte. Un voyant lointain peut révéler la présence d’une station sans permettre d’en lire la fonction.
3. Déclarer `use` sur chaque cible interactive, avec `at` pour la poignée et `range` pour la portée du geste. Sans ce champ, aucune action n’est comptée. Le segment depuis la main doit être assez court et libre. Par défaut, il faut aussi pouvoir lire la cible et voir la poignée depuis l’œil. Mettre `needs_sight` à `false` dans `use` seulement si le jeu autorise l’action à l’aveugle.

Une boîte est opaque pour les canaux retenus, y compris au contact d’un bord, d’un coin ou d’une extrémité du segment. Placer les sondes juste devant les surfaces utiles, selon la précision réelle des collisions. Contrôler les positions incluses dans le décor avant de conclure qu’un abri protège le joueur.

## Mesurer l’alerte avant le danger

Chaque entrée facultative de `threats` reprend `at`, `facing`, `fov_deg` et `range` depuis la source du tir. Elle indique aussi `signal`, l’identifiant d’une cible de type signal, et `warning_s`, le temps de réaction visé. L’exposition est possible si le point `hit` se trouve dans le cône et à portée de tir sans obstacle du canal `fire`. L’orientation du joueur n’influence pas ce test.

En présence de menaces, inclure chaque poste dans au moins un trajet de `routes`. Chaque trajet est une liste de couples `post` et `at_s`. Les secondes partent de zéro et augmentent strictement. Utiliser les temps du chemin rapide et ajouter des postes à la première ouverture dans le couvert. Tester une reprise de sauvegarde sur son propre trajet, car les signaux lus avant la reprise pourraient manquer.

Pour chaque menace, le calcul compare le premier instant de lecture possible du signal avec la première exposition échantillonnée du trajet. Un signal lisible au même instant accorde zéro seconde. Une menace jamais en ligne de tir ne produit aucune entrée. Le modèle garde le souvenir du signal pour la suite du trajet. Séparer les cycles si chaque apparition doit être annoncée de nouveau.

## Exploiter les résultats

L’API `audit(plan)` renvoie `name`, `unit`, `status`, `issues`, `posts` et `routes`. Chaque anomalie comporte `code` et `detail`. En JSON, chaque poste donne ses cibles lisibles, ses interactions possibles et ses menaces. Chaque rayon enregistre sa distance, son angle si applicable, son résultat et le premier obstacle rencontré lorsqu’il est dans le cône et à portée. `routes` indique l’avance du signal en secondes dans `lead_s`, ou `null` si le signal manque.

| Codes | Correction à essayer puis à rejouer |
| --- | --- |
| `INSIDE` | Sortir la sonde de la boîte ou corriger les canaux de collision. |
| `VISIBLE_CLUSTER`, `USE_CLUSTER` | Identifier les commandes accessibles du même poste. Déplacer celles qui correspondent à des décisions distinctes et comparer les trajets. |
| `MISSING_VIEW`, `EARLY_REVEAL` | Vérifier le premier obstacle, le cadrage et la distance de lecture. Rehausser le repère ou décaler le décor qui trahit la surprise. |
| `NO_USE` | Examiner séparément le segment du geste, la visée sur la poignée et la lecture de la cible. |
| `EXPOSED`, `NO_CUE`, `SHORT_CUE` | Rejouer l’angle dangereux. Replacer le couvert ou le signal puis remesurer l’avance au passage le plus rapide. |

Le code 0 correspond à `within_model`, le code 1 à `review`, le code 2 à une entrée invalide ou illisible. Le modèle utilise des segments sans épaisseur et un cône circulaire en 3D. Il ignore les intervalles entre postes, la navigation, la rotation des obstacles, la lumière, le contraste, l’interface, les animations, les trajectoires courbes, les prérequis logiques et les délais de tir. Confirmer la visibilité et les actions en jeu avec la caméra, les collisions et les règles de la version testée.
