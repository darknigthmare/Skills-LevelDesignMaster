# Mesurer les temps d’accès sur le terrain

Un quartier peut offrir dix caisses à quelques pas de l’apparition et laisser tout le reste du trajet à sec. Pour repérer cette situation, mesurer deux choses séparément.

- Depuis chaque point du sol praticable, en combien de secondes le joueur rejoint-il le site le plus proche de chaque famille ?
- Depuis chaque départ, combien de sites **distincts** peut-il atteindre dans le délai choisi, en repartant du départ à chaque calcul ?

Ces questions ne donnent pas la durée d’une tournée de collecte. Pour savoir si les stocks tiennent sur un parcours complet, enchaîner avec le [test des réserves](ressources.md). Pour un réseau de routes avec sens uniques, transport ou téléportation, utiliser le [contrôle de monde ouvert](monde.md).

## Partir du jeu

Délimiter la surface que le joueur peut réellement utiliser. Exclure les toits inaccessibles, les décors lointains et toute zone volontairement hors jeu. Garder les espaces de respiration jouables et expliquer leur fonction. Séparer les étages, les variantes après destruction et les phases d’ouverture. Sur un monde 1:1, garder les coordonnées existantes. Comparer les activités et l’accès à leur entrée.

Choisir une vitesse soutenue, le gabarit et un délai justifiés par la boucle du jeu. Refaire le test en changeant un seul paramètre à la fois. Si le départ est libre, relever plusieurs positions plausibles. Pour une extraction à horaire variable, exporter seulement les sites disponibles à cet instant et recommencer à chaque changement.

## Export de la scène

Le [petit exporteur JavaScript](../assets/sample-ground.mjs) s’utilise pendant le développement avec une fonction de collision synchrone. Il ne modifie pas la scène. Les autres moteurs peuvent écrire directement le même JSON.

```js
import { sampleGround } from "./sample-ground.mjs";

const json = sampleGround({
  name: "Dépôt des canaux",
  unit: "m", origin: [-4, -3], step: 1, width: 17, height: 7,
  speed: 2, moves: 8,
  starts: {"Porte ouest": [-4, 0], "Porte est": [12, 0]},
  groups: {
    Ravitaillement: {
      within_s: 2, min_pct: 65, max_near_start: 1,
      sites: {"Réserve ouest": [0, 0], "Réserve centrale": [4, 0], "Réserve est": [8, 0]}
    }
  },
  // Démonstration. Dans le projet, appeler ici la fonction de collision du joueur.
  canStand: (x, y) => x % 4 === 0 || y % 3 === 0
});
```

Enregistrer `json` dans un fichier de test du projet. En 3D, utiliser les deux axes au sol du même étage, par exemple X et Z. Pour un moteur en tuiles, tester les cases avec la largeur réelle du personnage. Vérifier les murs fins, portes et arêtes par déplacement continu dans le moteur. Un test effectué au centre des cellules peut manquer un obstacle entre deux centres.

## Format des données

| Champ | Mesure |
| --- | --- |
| `name`, `unit` | Nom de la variante et unité de longueur. |
| `origin`, `step` | Position du centre de la première case et pas strictement positif. La colonne i et la ligne j donnent `origin + [i, j] × step`, indices à partir de zéro. |
| `rows` | Lignes rectangulaires de même longueur. Un point désigne une position praticable, un dièse un obstacle. L’exporteur produit cette table à partir de `width`, `height` et `canStand`. |
| `speed`, `moves` | Vitesse positive en unités par seconde. Choisir 4 directions ou 8 avec diagonales de longueur `step × √2`. Aucune diagonale ne traverse un angle bloqué. |
| `starts` | Une ou plusieurs positions nommées pour compter les sites accessibles depuis un lieu. |
| `groups` | Familles indépendantes de sites. Chaque famille a un délai positif `within_s` et une table `sites` d’identifiants associés à des positions. Une famille vide signale une absence. |
| `radius` | Facultatif par famille, zéro par défaut. Rayon d’interaction direct autour de chaque site. Toutes les positions praticables dans le disque sont acceptées, même derrière une cloison. Si le jeu exige une poignée ou une ligne de vue, fournir la position du point d’usage accessible avec un rayon nul et vérifier la [visibilité](visibilite.md). |
| `min_pct`, `max_near_start` | Facultatifs par famille. Pourcentage minimal de positions desservies dans le délai et nombre maximal de sites dans ce délai depuis chaque départ. |

Toutes les positions sont exprimées dans l’unité du projet et doivent tomber sur des centres praticables. Ajuster le pas du relevé quand une position n’est pas représentable. L’outil refuse de déplacer lui-même un site sur une cellule voisine. Limites de 200 000 cases par carte, quatre millions de couples case-parcours et quatre millions de tests de portée potentiels. Si le relevé est trop grand, garder une marge de voisinage au moins égale au rayon d’accès plus la distance parcourable pendant le délai. Vérifier les frontières séparément et éviter de cumuler les surfaces qui se recouvrent.

## Comparer deux implantations

Depuis le dossier du skill, lancer avec Python 3.9 ou plus récent.

```sh
python scripts/coverage_map.py assets/coverage-before.json
python scripts/coverage_map.py assets/coverage.json --json
python scripts/compare_coverage.py assets/coverage-before.json assets/coverage.json --group Ravitaillement --html acces.html
```

Dans [le dépôt initial](../assets/coverage-before.json), les deux réserves latérales sont au milieu d’une allée bordée de murs. Il faut d’abord rejoindre les croisements pour accéder aux allées parallèles. En les déplaçant aux croisements dans [la variante](../assets/coverage.json), 47 positions sur 71 atteignent une réserve en deux secondes, contre 43 au départ. Les deux portes restent à portée d’une réserve. Rejouer depuis les zones qui perdent du temps avant de choisir la variante.

La recherche calcule les plus courts temps à partir de tous les points de prise, puis depuis chaque départ. `coverage_pct` inclut au dénominateur toutes les positions libres, y compris les îlots sans site. `p50_s`, `p90_s` et `max_s` décrivent les positions ayant un accès, en utilisant le rang entier supérieur pour les centiles. `isolated_at` et `farthest_at` fournissent des points à vérifier. La grille `bands` sépare les temps jusqu’à la moitié du délai, jusqu’au délai, jusqu’au double et au-delà, puis les zones inaccessibles (`X`) et les obstacles (`#`).

`SPARSE` indique une couverture sous la cible, `STACKED` un excès de sites autour d’un départ, `CUT_OFF` un départ sans accès à cette famille et `EMPTY` une famille vide. L’audit renvoie 0 si les règles sont respectées, 1 si un problème apparaît, 2 pour des données invalides.

La commande de comparaison garde le même sol, le même déplacement, les mêmes départs et les mêmes règles pour la famille choisie. Seules ses implantations peuvent varier. Ajouter `--note "source et limites"` pour expliquer le contexte. Le HTML autonome utilise JavaScript local. Il montre les points affectés, permet de changer le délai et de comparer un emplacement au clic ou au clavier. Le curseur modifie uniquement le seuil de lecture. `--json` conserve les durées, pertes et gains. La comparaison descriptive renvoie 0 si elle aboutit et 2 en cas d’erreur. Exécuter l’audit de chaque version pour obtenir le verdict sur ses seuils.

Une meilleure couverture peut réduire la tension ou amplifier un avantage de départ. Conserver les contraintes de progression, le rôle des lieux, les risques de l’accès et la diversité des ressources. Tester les réserves avec les autres joueurs, les portes verrouillées et le butin déjà consommé.
