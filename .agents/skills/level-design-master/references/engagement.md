# Où passe le temps de jeu ?

Utiliser cet audit quand plusieurs chronomètres tournent ensemble, quand deux boutons semblent mener au même résultat ou quand une partie paraît longue malgré peu de décisions. Les [sessions](sessions.md) suivent le parcours principal, le [rythme](rythme.md) mesure les écarts entre décisions et les [tours de cartes](tours.md) vérifient les coups légaux. Ici, partir des intervalles et des effets observés sur un même joueur.

```sh
python scripts/engagement.py assets/engagement.json --json
```

Le [lot fictif Estuaire](../assets/engagement.json) contient trois extraits indépendants. Les seuils de ces extraits ne fixent aucune norme de durée.

| Extrait | Observation | Action | Réflexion | Autres temps |
| --- | ---: | ---: | ---: | --- |
| Duel de cartes | 20 s | 5 s | 11 s | 1 s de pause, 1 s d’effet visuel, 2 s d’attente |
| Chantier | 40 s | 27 s | 10 s | Trois attentes de 1 s |
| Liaison | 32 s | 25 s | 3 s | 2 s de chargement, 2 s d’effet visuel |

Sur le chantier, 22 des 25 secondes de séchage recouvrent des actions ou de la réflexion. Raccourcir la fabrication de 22 secondes ne ferait donc pas nécessairement gagner autant au joueur. Rejouer le chantier en retirant les tâches parallèles et mesurer le blocage réel.

## Capturer une partie

Déclarer `name`, `build`, `source` (`game` ou `synthetic`) et `attempts`. Chaque extrait comprend `id`, `genre`, `observed_ms`, `limits` et `spans`. Utiliser une horloge monotone commune. Chaque intervalle porte un `id` unique, un `kind`, un début inclus `begin_ms` et une fin exclue `end_ms`, en millisecondes entières depuis le départ. Séparer les joueurs et les versions.

- `action` décrit `verb`, `target`, `before` et `after`. Relever les mêmes variables avant et après, sous forme d’entiers ou de libellés. Un changement crédite la durée de commande. Exclure les identifiants d’événements, compteurs de clics et horloges. Séparer le geste du délai automatique qui le suit.
- `think` documente une réflexion observée. Le champ `for` désigne l’action comportant la décision. L’intervalle doit tenir entre son ouverture et le début de l’action. Une absence d’entrée ne suffit pas à déduire une réflexion.
- `wait` suit une attente imposée, même en arrière-plan. `cosmetic` couvre un habillage sans conséquence jouable. Si aménager la ville est l’objectif, relever l’aménagement comme une action avec un état pertinent.
- `pause` et `load` ne peuvent recouvrir une action ou une réflexion. Laisser les périodes inconnues visibles. Un trou de capture produit `ENGAGE_GAP`.

`raw_ms` additionne les pistes séparément. `timeline` attribue chaque milliseconde une seule fois, par priorité décroissante de pause, chargement, action avec changement, réflexion, répétition, premier geste sans changement, cosmétique puis attente. Le temps `engaged_ms` additionne `active_ms` et `thinking_ms`. `parallel_ms` mesure la durée avec plusieurs pistes. `overlap_ms` mesure le surplus qu’entraînerait l’addition des actions avec changement et des réflexions simultanées. Trois actions simultanées de 1 s produisent 1 s active et 2 s de surplus.

Un geste sans changement devient une répétition si le verbe, la cible et l’état initial sont identiques à un geste sans changement déjà rencontré depuis la dernière progression. Le contrôle utilise l’ordre des fins d’action. `repeats` cite le geste précédent. Deux franchissements de la même digue restent valides si le lieu atteint change.

## Comparer les options

Ajouter `decision` à l’action retenue. Renseigner `open_ms`, l’horizon commun `horizon`, le choix joué `chosen`, les critères `criteria` et les options légales `options`. Pour chaque option, renseigner exactement les mêmes scénarios et les mêmes critères jusqu’à cet horizon. Comparer les ressources restantes, les risques et les possibilités futures. Employer `min` ou `max` pour les entiers. Réserver `same` aux effets sans ordre naturel, par exemple la spécialité d’un allié qui change l’étape suivante.

Avec `coverage` à `complete`, deux options sont équivalentes si tous leurs résultats coïncident. Une option en domine une autre si elle préserve les effets sans ordre, ne fait jamais moins bien et fait strictement mieux sur au moins un critère d’un scénario. `evidence` fournit un exemple de l’avantage. Une seule réponse adverse défavorable suffit à empêcher cette conclusion.

`frontier` retient un représentant par option distincte non dominée. `meaningful` compte les décisions avec au moins deux représentants et un changement effectif. Si les réponses adverses, coûts ou suites restent incomplets, mettre `coverage` à `sample`. Le script suspend les conclusions et le décompte pour cette décision. La réflexion observée reste mesurée.

## Vérifier les alertes dans le moteur

Dans `limits`, fixer `min_active_ms`, `min_decisions`, `max_wait_ms` et `max_cosmetic_ms` d’après les objectifs du passage. Les codes ci-dessous portent le préfixe `ENGAGE_`.

| Alerte | Contrôle à reproduire |
| --- | --- |
| `CLAIM`, `ACTIVE` | Déclarer `claimed_active_ms` à 16 000 sur le duel. L’excédent est de 11 000 ms. Revoir séparément le plancher d’action. |
| `WAIT`, `COSMETIC`, `STRETCH` | Réduire `max_stretch_ms` du duel à 2 999. L’effet visuel puis l’attente forment un bloc de 3 s. `padding_ms` cumule ces périodes avec les gestes sans changement. `longest_padding` localise le plus long bloc. Le plafond de bloc est facultatif. |
| `OVERLAP`, `UNCHANGED`, `REPEAT` | Vérifier les pistes communes puis rejouer les commandes avant et après un changement d’état. Les tolérances `max_overlap_ms`, `max_unchanged_ms` et `max_repeat_ms` valent zéro par défaut. |
| `EQUIVALENT`, `DOMINANT`, `FEW` | Dans le chantier, passer le coût du mur à 3 bois. À prix égal, il protège plus de parcelles. Ramener aussi sa protection à 2 pour obtenir deux options équivalentes. Tester séparément les coûts d’entretien ou la perte de terrain si le jeu les applique. |

La qualité de la preuve dépend des variables retenues. Le script ne rejoue pas le moteur, ne vérifie pas la cohérence entre deux instantanés distincts et ne déduit ni l’intention du joueur ni son intérêt. Reprendre le même état sauvegardé, la même graine et les mêmes commandes adverses pour chaque variante. Vérifier les effets différés après reprise. Une trace synthétique reste une hypothèse.

Limites par lot de 500 parties, 100 000 intervalles dont 20 000 au plus par partie, 100 000 paires d’options et deux millions de comparaisons élémentaires. Une décision accepte 2 à 12 options, 1 à 16 scénarios et 1 à 16 critères.
