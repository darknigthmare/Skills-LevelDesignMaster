# Mesurer le temps réellement joué

Partir d’une partie complète, depuis la prise de contrôle jusqu’à la validation du résultat. Chronométrer séparément les premières parties, les routes directes connues et les explorations libres. Une limite de 90 secondes indique quand survient l’échec. La victoire peut être beaucoup plus rapide.

```sh
python scripts/sessions.py assets/sessions.json --json
```

Le [canal](../assets/sessions.json) est simulé. La tentative A01 prend 447 s. Elle comprend 382 s sur le parcours principal, 28 s de détour, 20 s de reprise et 17 s hors jeu. Seules les 382 s alimentent la comparaison des durées principales.

## Brancher un relevé de test

Utiliser la version de jeu et un identifiant unique par tentative, sans donnée personnelle. Un moteur JavaScript peut importer [session.mjs](../scripts/session.mjs) dans une instrumentation de test. L’horloge est monotone. Le module ne pose aucun écouteur et ne transmet rien. Relier chaque appel à l’événement indiqué dans le jeu.

```js
import {beginAttempt} from './scripts/session.mjs'

const run = beginAttempt({id:'s01', profile:'discovery', source:'new_player', zone:'quai'})
// À l'ouverture effective de la porte
run.accept('ouvrir', 'sas', 'passage dégagé')
// Lors du chargement puis de la reprise du contrôle
run.change('load')
run.change('main', 'atelier')
// Quand le moteur confirme la fin
const sample = run.finish('completed')
```

Ajouter `sample` au tableau `attempts`. Réserver `source: "game"` à un relevé du jeu. Déclarer `synthetic` pour les simulations. Dans chaque tentative, choisir `source` parmi `bot`, `author`, `new_player` et `profile` parmi `direct`, `exploration`, `discovery`. Garder un seul profil par lot, conserver les abandons avec `outcome: "abandoned"`. Appeler `finish` une seule fois après un temps écoulé positif.

Avec un autre moteur, produire les mêmes `spans`. Chaque intervalle commence à la fin du précédent, initialement à 0. `until_ms` est une heure relative cumulée entière en millisecondes. Attribuer une seule catégorie à la fois. `main` couvre l’action principale, `optional` le facultatif, `replay` la reprise, `wait` l’attente imposée, `load` le chargement, `pause` le menu et `cinematic` la séquence passive. Une réflexion libre fait partie du jeu. Un choix dans un dialogue aussi.

Dans les trois premières catégories, associer éventuellement à la fin d’un intervalle une `action` avec `verb`, `target` et `effect`. Enregistrer les changements acceptés par le moteur. Écarter les pressions refusées, les images de maintien et les simples mouvements de souris. Deux actions simultanées sont permises. Elles n’ajoutent aucune durée fictive.

## Interpréter les écarts

- `min_main_ms` et `min_targets` s’appliquent aux fins. Les couples zone et cible sont comptés sur la voie principale.
- `max_same` détecte la répétition du même verbe sur la même cible dans la même zone, même si les effets changent. Seules les actions principales participent à la série. Si une balise permet une sortie en trois activations, vérifier si c’est un secours intentionnel. Sinon, proposer un indice perceptible, une décision et une conséquence distincte. Préserver la possibilité de jouer assis.
- `max_gap_ms` inclut le début et la fin. Un écart long invite à examiner la séquence. La conduite, une observation attentive ou une longue manœuvre peuvent l’expliquer.
- `max_passive_pct` limite si nécessaire la part cumulée des quatre catégories hors jeu sur la durée totale.

Les `runs` en secondes sont exploitables par les [essais](playtest.md) et les [références](references-jeu.md). Avec `plan` et `sessions` dans la [revue](revue.md), l’analyse des parties est automatique. Une session enregistrée par un robot garde son origine, même sur une vraie version du jeu.
