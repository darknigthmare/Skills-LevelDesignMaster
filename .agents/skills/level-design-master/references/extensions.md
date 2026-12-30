# Comparer des agrandissements sans changer les règles

Un prototype trop court a besoin de contenu jouable. Commencer par un [plan de référence](audit.md) qui décrit ce que le moteur autorise, y compris les raccourcis. Établir plusieurs interventions concrètes sur les liaisons trop pauvres. Chaque intervention doit permettre une décision et donner un résultat observable avant la prochaine.

```sh
python scripts/extensions.py assets/extensions.json --json
python scripts/export_plan.py assets/extensions.json proposition.json
python scripts/audit.py proposition.json
```

## Décrire des variantes

- Dans [les îlots](../assets/extensions.json), `base` reprend le format d’`audit.py`. `budget` est le coût de production maximal en unités entières communes. Par exemple, chiffrer le travail en demi-journées en comptant collisions, scripts, animation et tests. `min_half_s` impose éventuellement une durée minimale si toutes les actions prennent la moitié du temps prévu.
- Chaque option de `options` a un nom, une liaison dirigée `edge` déjà présente, un `cost` positif et une liste `steps` de 1 à 20 étapes ordonnées. Les options sur la même liaison s’excluent. L’absence de changement est toujours essayée. Les candidats doivent être indépendants entre liaisons.
- Une étape apporte un `id` inédit, une `zone`, un déplacement positif `distance` et une action `choice` avec sa conséquence `effect`. Renseigner deux estimations actives `play_s` et `rush_play_s`. Inclure uniquement le travail nouveau. La liaison d’origine et sa durée suivent la nouvelle séquence.
- Les nouvelles étapes héritent des contraintes d’accès et des vitesses de la liaison. Tous les passages de découverte et d’exploration sur cette liaison sont mis à jour. Le trajet direct est recalculé sur le graphe complet. Une branche réellement facultative reste exclue des ajouts.

## Comprendre le choix

Le moteur de recherche conserve cibles, objectifs, vitesses, attentes et connexions d’origine. Il teste jusqu’à 4 096 combinaisons, avec une limite de taille pour les grands graphes. Il minimise le coût puis le nombre d’interventions. À égalité, il préfère la meilleure durée avec actions écourtées puis l’ordre des noms. `feasible` compte les variantes conformes avant budget. `rejected_by` compte les variantes rejetées par motif, plusieurs motifs pouvant concerner le même plan.

La darse et la digue ajoutent quatre séquences. Le trajet passe de 130 à 670 s actives, le direct de 50 à 300 s. Il reste 455 s si les actions durent moitié moins longtemps. Sur place, vérifier que les deux rives offrent des conséquences différentes. Une description textuelle ne crée ni le mécanisme ni la géométrie correspondants.

Réduire `budget` à 5 pour reproduire `EXTENSION_COST`. Le rapport garde la proposition de coût 7 pour arbitrage. `NO_EXTENSION` indique qu’aucune combinaison ne satisfait les contraintes. Dans les deux cas, aucun export n’est créé. Si une porte autorise la sortie sans l’objectif principal, résoudre le problème de logique avant de proposer des mètres supplémentaires. Pour des alternatives qui changent les connexions, tester chaque autre graphe séparément.
