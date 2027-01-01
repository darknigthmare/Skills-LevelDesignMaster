# Composer une mission longue et mesurer ses détours

Partir du temps de jeu souhaité et des vitesses relevées dans le jeu. Construire une suite de situations où chaque action change la suivante. Si le trajet rapide est trop court, ajouter une décision jouable avec une conséquence, puis chronométrer de nouveau. Écarter les attentes forcées, les allers-retours identiques et les mètres sans enjeu.

Depuis le dossier du skill, lancer le [scénario Estuaire](../assets/expedition.json) avec Python 3.9 ou supérieur.

```sh
python scripts/expedition.py assets/expedition.json --json
```

## Comparer les formats

Le pilote est retrouvé au pont, le treuil redémarre, puis l’équipe gagne le déversoir avant le bac. Sur cette trame, 14 séquences facultatives donnent 16 384 combinaisons. Les formats sont choisis séparément. La mission de 45 minutes passe au dépôt ferroviaire, celle de 60 minutes l’évite.

| Durée principale | Séquences | Distance | Sites de décision | Parcours rapide |
| --- | ---: | ---: | ---: | ---: |
| 20 min | 6 | 1 725 m | 4 | 9 min 22 s |
| 45 min | 11 | 4 323 m | 7 | 21 min 15 s |
| 60 min | 14 | 5 607 m | 8 | 28 min 42 s |
| 90 min | 20 | 8 478 m | 8 | 45 min 18 s |

Ces valeurs sont des hypothèses de conception. Pour les remplacer, renseigner `name`, `unit`, `speed`, `fast_speed` en unités par seconde, puis trois listes.

- **`stages`** contient 2 à 64 séquences dans leur ordre de jeu. Décrire `id`, `zone`, `kind`, `action`, `effect`, `distance`, `active_s` hors déplacement et `pressure` de 0 à 5. La première, la dernière, celles marquées `fixed` et leurs prérequis sont obligatoires. Dans `needs`, citer uniquement des étapes antérieures. Ainsi `corde` nécessite `sonar` pour savoir où chercher la famille. Un `escape` propose une autre action pour atteindre le même résultat, avec ses propres distance, durée et pression.
- **`targets`** contient 1 à 10 budgets distincts en `minutes`. Régler la tolérance `tolerance_s`, le plancher rapide `min_fast_s`, le nombre de familles `min_kinds` et la plus longue série autorisée de séquences de pression ≥ 4, `max_hot`. Ajouter au besoin `min_distance` et `min_decisions`. Un lieu d’arbitrage correspond à une étape avec alternative ou départ de détour. Plusieurs options à la même étape comptent une fois.
- **`rewards`** contient jusqu’à 24 détours. Utiliser `[]` si aucun n’est prévu.

Dans `formats`, lire `timeline` pour les horaires de référence. Chaque séquence dure `ceil(distance / speed) + active_s` secondes. Le total `formats[].active_s` **inclut** le trajet. Sur 20 minutes, il cumule 575 s de déplacement et 625 s d’interactions. Le trajet principal exclut les détours et les alternatives.

Rejouer aussi `speedrun`. Le modèle emploie `fast_speed`, divise les secondes d’interaction par deux en arrondissant vers le bas (minimum 1 s si l’interaction est positive) et retient les options les plus rapides, détours rentables compris. Le résultat `fast_s` dépend de cette hypothèse. Seul le parcours principal sert à vérifier la distance et les séries de forte pression.

## Faire payer le détour au bon endroit

Donner à chaque détour un `id`, un indice perceptible `clue` à la sortie de `at` et une étape ultérieure `target` propre à ce détour. Décrire le coût du détour et de l’option débloquée `unlock` avec `action`, `distance`, `active_s` et `pressure`. Les deux étapes doivent figurer dans le format pour que le détour soit évalué.

- **Badge du gardien.** Le voyant au sémaphore attire vers la cabine. Secourir le gardien coûte 60 s. Dans la galerie, le passage protégé prend 80 s. La meilleure voie libre prend 194 s. Le gain net vaut donc 54 s, contre 31 s en jeu rapide.
- **Lampe de plongée.** Libérer la plongeuse coûte 75 s et son intervention prend 160 s au lieu de 230 s en solo. Les 5 s perdues achètent 3 points de pression en moins. La route rapide ignore ce détour.

Le calcul de `net_s` compare au meilleur temps libre et celui de `relief` à la plus faible pression libre, alternative comprise. Ces deux références peuvent différer. Chaque seuil positif parmi `min_net_s` et `min_relief` doit être atteint. Zéro désactive le critère et au moins un seuil est obligatoire. `WEAK_REWARD` signale un échec sur un format retenu. La sélection du format ne garantit donc pas la valeur de ses récompenses.

## Mettre les hypothèses à l’épreuve

1. Dans une copie, garder la cible de 20 minutes et porter le seuil du badge à 55 s. Vérifier `WEAK_REWARD`. Rétablir 30 s puis porter `min_fast_s` à 563 s. Vérifier `NO_MISSION`. Avec `MISSION_LIMIT`, la recherche reste incomplète. Réduire les options étudiées ou ajuster `max_states` de 65 536 par défaut à 200 000 au plus.
2. Dans le moteur, parcourir chaque raccord après suppression des étapes facultatives. Vérifier en particulier que le chenal rapide donne encore accès au gardien. Le calcul suppose les détours indépendants et les raccords praticables. Il ne valide ni la géométrie ni les effets décrits en texte.
3. Faire jouer une découverte à l’aveugle puis une tentative optimisée sur la même version. Journaliser entrées, sorties, distances, indice vu, détour pris, bénéfice utilisé, échecs et reprises. Comparer les temps hors pause et chargement, puis réviser les estimations. Confronter la pression déclarée aux dégâts, erreurs ou ressources dépensées. Vérifier après rechargement que le bénéfice persiste sans double attribution.

En **2D ou FPS**, mesurer le trajet praticable et tester le raccourci avec le vrai contrôleur. En **course ou monde ouvert**, vérifier qu’une piste secondaire rejoint les contrôles requis. En **construction**, tester un chantier facultatif qui réduit la charge d’une crise ultérieure. Pour un **jeu de cartes**, fixer les distances à zéro, conserver des vitesses positives et mesurer les décisions en secondes. Vérifier séparément la légalité des tours et les ressources avec [les choix à règles discrètes](choix.md).
