# Contrôler un tour par les portes réellement franchies

Enregistrer un tour complet du véhicule du joueur, depuis **avant** la ligne de départ jusqu’à **après** la ligne d’arrivée. Utiliser le point qui déclenche le chrono dans le moteur. Refaire le relevé pour la trajectoire normale, la coupe d’un virage, le passage par un pont superposé et le demi-tour à la dernière porte. Pour dimensionner les virages et les freinages, consulter aussi [la conduite](course.md).

Depuis le répertoire du skill, lancer le [sprint du silo](../assets/gates.json).

```sh
python scripts/gates.py assets/gates.json --json
```

## Préparer le relevé

| Champ | Mesure |
| --- | --- |
| `name`, `unit` | Nom du tour et unité spatiale commune. Pour des positions sous le mètre, convertir toutes les longueurs et vitesses en centimètres et en centimètres par seconde. |
| `samples` | Liste [temps en ms, x, y, z] par relevé, temps croissants. Utiliser x et y au sol et z vers le haut. En 2D fournir zéro en z. |
| `max_sample_ms` | Délai maximal acceptable entre deux relevés. Le fixer selon le plus petit virage et la vitesse maximale du jeu. |
| `max_speed` | Vitesse maximale admise en unités par seconde, boosts compris. |
| `gates` | Liste ordonnée de portes aux identifiants `id` uniques. La première sert au départ et à l’arrivée. L’inscrire une seule fois. |
| `a` et `b` | Extrémités [x, y] de la porte finie. Le sens valide est vers la droite en regardant de a vers b dans un repère x vers la droite et y vers le haut. Si a vaut [0, -5] et b vaut [0, 5], traverser vers x croissant. Inverser les extrémités pour inverser le sens. |
| `z_range` | Intervalle facultatif [bas, haut]. Le définir sous les ponts et sur les circuits à étages. Sans cet intervalle, la porte est valable à toute hauteur. |
| `min_leg` | Longueur minimale de trajectoire depuis la porte précédente, y compris du dernier contrôle vers la ligne. Choisir la plus courte ligne autorisée avec une marge de mesure. Zéro désactive ce contrôle local. |

Utiliser des entiers de valeur absolue au plus un milliard. Temps et distances minimales sont positifs ou nuls. Les deux plafonds sont strictement positifs. Prévoir de 2 à 128 portes et de 2 à 50 000 relevés. Le produit des deux effectifs est limité à deux millions, le nombre de contacts à 20 000.

## Lire les preuves

Le calcul interpole linéairement entre positions. Un segment peut franchir plusieurs portes. L’ordre utilise les temps fractionnaires exacts avant conversion pour le rapport. Un seul relevé sur le plan avec changement de côté compte une fois. Un simple contact intérieur qui repart du même côté ne compte pas. Un passage au-delà des extrémités ou au-dessus du volume est ignoré.

- `crossings` liste les contacts, leur temps, l’indice du segment à partir de zéro et la fraction parcourue sur ce segment. `REVERSE` signale le sens interdit. `AMBIGUOUS` indique un bord touché, une trajectoire qui reste sur le plan, une trace qui commence ou finit sur la porte ou des contacts simultanés. Revoir la position des volumes et la fréquence de mesure.
- `expected` donne la séquence complète avec retour à la ligne. `observed` retient les franchissements francs dans le bon sens. `ORDER` signale le premier décalage ou un passage supplémentaire. `INCOMPLETE` signale une séquence interrompue.
- Quand la séquence correspond, `legs` donne la longueur en trois dimensions et la durée entre intersections. `SHORTCUT` signale un tronçon trop court. Vérifier la coupe en jeu puis déplacer ou ajouter un contrôle si la trajectoire illégale reste praticable.
- `SAMPLE_GAP` et `SPEED` indiquent respectivement un intervalle sans relevé trop long et une vitesse moyenne excessive entre deux positions. La valeur `lap_ms` est réservée aux tours sans écart. Le code 0 correspond à ces tours, 1 aux points à revoir, 2 aux entrées invalides.

## Reproduire une coupe

Le tour témoin dure environ 13 167 ms. Dans une copie, remplacer le troisième relevé `[2000, 20, 10, 0]` par `[2000, 20, 0, 0]`. Le véhicule traverse toutes les portes dans le bon sens mais coupe la chicane. Le tronçon vers le silo passe de 78,28 à 70 m pour 75 m attendus. Le contrôle émet `SHORTCUT`. Replacer le relevé d’origine puis inverser les extrémités du silo pour isoler une erreur de sens.

Une ligne brisée peut sous-estimer une courbe et manquer un aller-retour entre deux positions. Les seuils de distance ne prouvent pas le respect des limites de piste. Comparer les contacts à ceux du moteur avec les volumes réels, la largeur du véhicule, les réapparitions et les embranchements autorisés. Donner un relevé et un ordre de portes distincts pour chaque variante.
