# Limiter ce que coûte un échec

Pour chaque route, recenser les échecs au combat, après un saut et à la fin d’un puzzle. Vérifier aussi les sauvegardes déclenchées derrière une porte qui se verrouille, après une dépense rare ou au passage d’une zone chargée à la demande.

```sh
python scripts/checkpoints.py assets/checkpoints.json --json
```

Le [port](../assets/checkpoints.json) dure 1 440 s actives. Le cas le plus cher survient à 812 s, après la reprise à 475 s. Il faut rejouer 337 s et charger 10 s. Le plafond de 360 s est une hypothèse propre à cet exemple.

## Construire les données

- `name` décrit le scénario. `duration_s` et `max_retry_s` sont des secondes entières positives. `max_new` limite les ajouts disponibles. En [revue](revue.md), `match_route` relie la durée au `plan` courant.
- `saves` contient jusqu’à 1 500 emplacements avec `id`, `at_s` distinct, `load_s`, `existing` et `safe`. Départ existant à zéro. Marquer un site sûr après essai du chargement à froid, orientation, contrôle rendu, collision, ressources vitales et absence de dégâts inévitables. Un candidat exposé est exclu. Une sauvegarde existante dangereuse déclenche `UNSAFE_SAVE` et suspend la proposition.
- Sur chaque reprise existante, exporter deux dictionnaires plats `expected` et `restored`. Comparer les mêmes clés métier avant et après rechargement. Exemples utiles, stock de clé, pont ouvert, compagnon vivant, phase du boss et objectif actif. Un booléen ne vaut pas un entier. Une clé supplémentaire ou absente déclenche aussi `SAVE_STATE`. Sans relevé, la reprise reste dans `untested`.
- `failures` accepte jusqu’à 50 000 cas. Chaque `id` indique un échec à `at_s` dans le temps actif de la route. Utiliser `count` pour les occurrences observées, 1 par défaut. Si l’échec et l’enregistrement ont la même seconde, l’échec précède la sauvegarde. Séparer des événements si le moteur les ordonne autrement.

## Essayer la correction

Dans une copie, passer la sauvegarde `courant` en candidat avec `existing` à faux et retirer ses deux états. La reprise depuis `rive` coûte alors 556 s. Le calcul propose de rétablir `courant`. À coût d’installation égal, il minimise la somme des temps de reprise pondérés par les fréquences. Toutes les reprises existantes restent imposées. Vérifier la liste `proposal.add` même si le budget est dépassé.

| Signal | Décision |
|---|---|
| `RETRY` | Rejouer le pire échec avec le temps de chargement réel, puis essayer le site proposé. |
| `SAVE_GAP` | Aucun sous-ensemble des sites sûrs ne convient. Chercher un autre palier, une reprise de phase ou une liaison courte déjà déverrouillée. |
| `SAVE_BUDGET` | Comparer le nombre minimal d’ajouts au budget et retester d’autres sites. |
| `SAVE_STATE` | Corriger la persistance avant de conclure sur la durée. Le calcul de distance temporelle n’établit pas que la partie reste finissable. |

Ce modèle traite un parcours linéaire et les échecs fournis. Sur un monde ouvert, isoler les retours à sens unique et les états du monde. Contrôler les [traces](traces.md) et essayer les branches depuis le dernier état restauré. Ne jamais comptabiliser le temps rejoué dans la longueur utile.
