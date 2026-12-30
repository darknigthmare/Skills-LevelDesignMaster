# Contrôler plusieurs mondes générés

Un changement de décor peut laisser intact le même enchaînement de tâches. Pour comparer des mondes, conserver les décisions obligatoires dans l’ordre et rejouer les cas difficiles après chaque changement de génération, de navigation ou de chargement.

```sh
python scripts/seeds.py assets/seeds.json --json
```

Le [lot fictif](../assets/seeds.json) décrit huit essais, deux par graine. Les quatre séquences sont distinctes et leur durée médiane est de 537 s. Cet échantillon sert à tester le format. Déterminer le nombre d’essais du projet en fonction de la diversité des biomes, des modes de déplacement et des risques de blocage.

## Produire la série

1. Figer `build`, `profile` et `name`. Préciser version, machine, résolution, état des caches, difficulté, équipement et politique du robot ou du joueur. Faire des lots indépendants si l’un de ces facteurs varie.
2. Choisir avant l’exécution des graines ordinaires et des extrêmes connus. Conserver les anciens blocages dans `required`. Utiliser des chaînes exactes comme `"0017"`. Dans `targets`, définir `min_seeds` et éventuellement `min_repeats` par graine.
3. Enregistrer un élément `runs` par tentative, y compris les blocages, dans la limite de 50 000. Donner `seed`, `outcome` (`completed` ou `blocked`), `active_s` et `signature`. Cette dernière est la liste ordonnée des actions ou des changements d’état. Pour un parcours interrompu, garder le préfixe accompli, même vide. Un identifiant de tuile, un nom de lieu ou un numéro aléatoire ne suffit pas à caractériser une nouvelle décision.
4. Si la plateforme est instrumentée, exporter `frame_p95_ms`, `peak_mb` et `stall_ms`. Fixer seulement les budgets mesurables, `max_frame_p95_ms`, `max_peak_mb` et `max_stall_ms`. Chaque budget exige son relevé pour chaque tentative. Le pire 95e centile parmi les tentatives reste distinct d’un centile recalculé sur toutes les images.

## Interpréter les écarts

- Examiner d’abord `SEED_BLOCKED`, `UNSTABLE` et la liste `rerun`. Reproduire au même point de départ avec les mêmes commandes. Si la différence est due au joueur, stabiliser le profil avant d’accuser le générateur. `MISSING_SEED`, `TOO_FEW` et `REPEATS` indiquent les données à compléter.
- Les bornes `min_active_s` et `max_active_s` s’appliquent à chaque fin. La médiane descriptive prend la médiane de chaque graine stable terminée puis celle du lot. Elle ne masque aucun trajet trop court.
- `min_unique_pct` compare le nombre de séquences distinctes au nombre de graines stables terminées. `max_dominant_pct` limite la part de la séquence la plus fréquente. Chaque graine pèse une fois. Les doublons sont comparés après retrait des espaces externes et normalisation de la casse. Les graines inachevées ou instables restent signalées à part.
- `NO_SAMPLE` signale une mesure manquante. Pour `FRAME`, `MEMORY` ou `STALL`, rejouer la transition concernée à froid et à chaud. Séparer le coût du chargement, de la simulation et de l’affichage avant de réduire la population.

Pour un contre-exemple, recopier la signature de `0017` sur les deux essais de `0042` et `0128`. Le lot tombe à 50 % de séquences distinctes, la plus fréquente couvrant 75 % des graines. Modifier les contraintes de parcours ou les interdépendances d’objectifs. Rejouer les anciennes graines puis un nouvel échantillon. Le calcul décrit le lot fourni et ne garantit aucune proportion dans les mondes futurs.
