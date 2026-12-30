# Placer les ressources avant les obstacles

Tester une séquence de dépenses dans laquelle le joueur peut emporter un stock limité. Exemples possibles avec des munitions dans un FPS, des filtres de survie, des matériaux avant un chantier, des cartes interchangeables ou des batteries pour une expédition pacifique. Mesurer les coûts sur le parcours et la difficulté concernés. Étiqueter les hypothèses tant que les données ne viennent pas du jeu.

Depuis le dossier du skill, exécuter avec Python 3.9 ou supérieur.

```sh
python scripts/supplies.py assets/supplies.json
python scripts/supplies.py assets/supplies.json --json
```

## Lire l’exemple fictif

La mission demande quatre charges pour analyser les dépôts de la grotte. Le joueur peut en porter dix. Le poste de mesure est le dernier lieu où placer une prise garantie avant la traversée. Une batterie fournit quatre charges et une boîte fournit trois filtres.

| Variante | Charges à l’entrée de la grotte | Filtres à l’entrée | Minimum supplémentaire au poste |
| --- | ---: | ---: | --- |
| `main`, chemin direct | 3 | 4 | 1 batterie |
| `rich`, avec le détour | 5 | 4 | Aucune prise |
| `poor`, pertes et prise manquée | 1 | 0 | 1 batterie et 1 boîte de filtres |

Le programme signale une dépendance au détour et un manque de filtres en cas de pertes. Envisager de déplacer la batterie facultative sur le passage obligé, à côté du chargeur visible, et d’ajouter une boîte au casier de protection. Dans la copie du plan, retirer la batterie de `optional`, porter chaque quantité dans `pickups` à deux et consommer les deux emplacements de `slots` au poste. Relancer le test. En découverte, deux des quatre charges supplémentaires débordent au poste, mais les deux conservées suffisent. Le chargeur du refuge arrive trop tard pour sauver la traversée.

Vérifier en jeu la visibilité, l’accès avant le verrou, la récupération après une sauvegarde et l’effet des prises excédentaires. Si le détour perd son intérêt après le déplacement, lui donner une récompense utile qui reste facultative.

## Renseigner une séquence

Donner un `name` au plan. Déclarer dans `resources` chaque ressource avec son stock `initial`, sa capacité `capacity` et le rendement constant `per_pickup` d’une prise entière. Utiliser des entiers, une capacité et un rendement strictement positifs, et un départ entre zéro et la capacité. Choisir la plus petite unité commune si nécessaire.

Découper `stages` dans l’ordre réel. Donner un `name` unique par étape et un objet `cost`, éventuellement vide. Les autres champs sont facultatifs. Dans chaque table, associer les noms de ressources à des entiers positifs ou nuls. Une entrée absente vaut zéro.

| Champ | Mesure |
| --- | --- |
| `cost` | Unités consommées par l’obstacle. En cas de récupération pendant l’obstacle, le découper à cet endroit. |
| `pickups` | Nombre de prises existantes sur la route directe, accessibles **avant** l’obstacle. |
| `optional` | Prises supplémentaires disponibles grâce à un détour réalisable sans coût supplémentaire. |
| `missed` | Nombre de prises existantes manquées en variante pauvre, au plus égal à `pickups`. |
| `waste` | Unités dépensées en plus dans cette même variante, par exemple des tirs ratés. |
| `recover` | Unités récupérées automatiquement avant les prises, par exemple une production garantie ou une régénération mesurée. |
| `refill` | Liste de noms de ressources remises à pleine capacité avant les prises. Exclure ces ressources de `recover` à cette étape. |
| `slots` | Nombre d’emplacements libres réellement utilisables pour des prises **supplémentaires garanties** avant cet obstacle. Sans emplacement déclaré, aucune proposition à cet endroit. |

Les emplacements sont indépendants et réservés à leur ressource. Ne pas promettre le même casier à deux objets incompatibles. Reporter un butin de fin de combat au début de l’étape suivante. Une simple recharge d’arme depuis la réserve ne crée pas de munitions. Pour les cartes, compter seulement les pioches garanties de cartes interchangeables. Pour les tirages, les coûts alternatifs et les décisions d’achat, examiner aussi les [choix et états accessibles](choix.md).

## Décider du placement

Les trois variantes partagent les mêmes étapes. `main` utilise les prises de base. `rich` ajoute les prises facultatives. `poor` enlève les prises manquées et additionne les pertes aux coûts. Tester séparément un détour payant, une bifurcation qui change les dépenses ou un chargement de sauvegarde avec un autre stock.

Dans `routes`, chaque variante indique le premier obstacle non franchissable (`first_break`), puis le minimum total de prises à ajouter (`minimum_extra`). Les propositions de `poor` suffisent également aux deux autres variantes dans ce modèle. **Ne pas additionner les corrections des trois variantes.** Rejouer les variantes après toute modification, notamment si les nouvelles prises peuvent elles aussi être manquées.

Pour chaque entrée de `resources` dans une variante, lire les champs suivants.

- `steps` suit cette ressource indépendamment jusqu’à son premier manque. Le stock entrant `incoming` reçoit la récupération puis les prises multipliées par leur rendement. Le surplus `overflow` est perdu. `before` est le stock plafonné disponible avant la dépense. `after` vaut `null` si `shortage` est positif. Après une rupture sur une autre ressource, la suite est une projection conditionnelle.
- `placements` donne les étapes et quantités supplémentaires minimales. `corrected_steps` montre la simulation corrigée si un ajout est nécessaire et réalisable. `extra` compte les nouvelles prises.
- Sur une simulation complète, `tolerance` mesure le supplément d’unités consommable **à cette seule étape** tout en finissant sans autre changement. Les tolérances ne se cumulent pas.
- Si `minimum_extra` vaut `null`, `blocked` identifie la première rupture qui persiste même en utilisant tous les emplacements utiles. Aucune proposition partielle pour cette ressource.

Le calcul remonte depuis la fin. Avant chaque obstacle, il faut son coût et la réserve nécessaire jusqu’aux approvisionnements suivants. Il retranche de ce besoin les récupérations et prises possibles pour déterminer ce qu’il faut conserver à l’étape précédente. Une recharge complète supprime cette réserve à transporter. Un passage en avant vérifie d’abord la faisabilité avec la capacité réelle. Il ajoute ensuite seulement les prises entières nécessaires pour atteindre chaque seuil au dernier site utile. Avec un rendement constant, avancer une prise qui pourrait attendre ne donne aucune unité supplémentaire et risque de gaspiller du stock au plafond. Cette propriété permet de minimiser le nombre de prises, sans optimiser leur intérêt tactique ni leur position exacte dans la scène.

| Signal | Enquête |
| --- | --- |
| `OPTIONAL_DEPENDENCY` | Cette ressource impose le détour pour terminer. Examiner un déplacement de prise vers le chemin principal. |
| `SHORTAGE` | Même les prises facultatives ne suffisent pas à cette ressource. Rejouer le premier manque. |
| `FRAGILE` | Le trajet direct passe mais la variante pauvre échoue. Vérifier si le risque est intentionnel et annoncé. |
| `CAPACITY` | Un coût dépasse la capacité en variante pauvre. Découper l’obstacle autour d’une vraie possibilité de reprise ou revoir la dépense. |
| `NO_PLACEMENT` | Les emplacements déclarés ne permettent pas de transporter assez de stock. Chercher un site plus tardif et accessible avant la rupture. |

Le code 0 (`within_model`) indique que les trois variantes actuelles terminent. Le code 1 (`review`) indique un point à examiner, même si une correction est proposée. Le code 2 signale une entrée invalide. Les quantités obtenues ne garantissent ni la lisibilité des prises, ni la difficulté, ni la qualité du rythme.
