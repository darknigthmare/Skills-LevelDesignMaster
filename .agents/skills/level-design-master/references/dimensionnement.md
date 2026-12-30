# Dimensionner un parcours avant de le construire

Utiliser cette estimation au début du blocage des volumes, des tuiles ou de la piste. Partir d’une durée active de découverte et d’un temps minimal pour le trajet direct. Mesurer la vitesse soutenue du personnage ou du véhicule dans un prototype. Séparer chaque changement de mode, de vitesse ou de raccourci. Si une valeur manque, étiqueter l’hypothèse et la vérifier dès le premier essai.

Depuis le dossier du skill, exécuter avec Python 3.9 ou supérieur.

```sh
python scripts/scope.py assets/scope.json
python scripts/scope.py assets/scope.json --json
```

## Exemple du delta

La cible fictive est de **20 à 25 minutes actives**, avec au moins 9 minutes en jeu rapide. Les trois phases prévoient ensemble 780 secondes d’action, 630 si le joueur résout les situations plus vite et 240 en jeu rapide. L’écluse existante impose 120 mètres, soit 60 secondes de déplacement normal. Le reste du temps de déplacement se répartit à 60 % à pied et 40 % en vedette. Le pilote expérimenté peut couper un quart du trajet nautique.

| Phase | Distance au minimum | Distance au maximum | Rapport au gameplay |
| --- | ---: | ---: | --- |
| À pied | 972 m | 1 188 m | Décider dans quel ordre isoler les pompes et lire les accès suivants. |
| Vedette | 2 592 m | 3 168 m | Anticiper les barrages, choisir une trajectoire et vérifier la coupe à grande vitesse. |
| Écluse | 120 m | 120 m | Réutiliser la structure existante et rétablir le courant. |
| Total | 3 684 m | 4 476 m | Longueur cumulée du trajet principal. |

En découverte, il faut au moins 360 secondes de trajet variable pour atteindre 20 minutes. Avec des actions écourtées, il en faut 510. Le parcours rapide exige 540 secondes de trajet variable **mesurées à vitesse normale**, car il en conserve la moitié à vitesse rapide après la coupe. Le plafond en autorise 660. À la borne basse, le joueur découvre la mission en 23 minutes, en 20 min 30 s si les actions sont écourtées et en 9 minutes sur le trajet direct. La marge rapide est nulle. Prototyper une valeur intérieure et mesurer la coupe dès que possible.

## Préparer le JSON

Reprendre `assets/scope.json`. Garder une seule unité de longueur `unit` et nommer le plan `name`. Fixer `targets.main_min_s` et `targets.main_max_s` en secondes positives ordonnées. Fixer `targets.rush_min_s` entre zéro et le maximum. Les phases de `phases` représentent des étapes consécutives du même parcours. Pour deux branches exclusives, comparer deux plans.

| Champ par phase | Mesure |
| --- | --- |
| `name` | Nom unique et fonction de la phase. |
| `speed`, `rush_speed` | Vitesses soutenues positives en unités par seconde de déplacement. La seconde est au moins égale à la première. |
| `play_s` | Temps actif hors déplacement en découverte. Exclure les attentes, chargements, détours facultatifs et reprises. Un combat joué en roulant ne rajoute que son éventuel temps hors déplacement. |
| `low_play_s` | Hypothèse basse d’action au même rythme de déplacement. Utiliser une résolution plus courte plausible, entre zéro et `play_s`. |
| `rush_play_s` | Temps d’action restant sur le trajet direct, entre zéro et `play_s`. Enlever explicitement les actions évitées. |
| `weight` ou `distance` | Choisir un poids positif pour une phase ajustable ou sa longueur fixe positive ou nulle. Une phase stationnaire peut utiliser `distance: 0` et des vitesses de 1. |
| `rush_fraction` | Fraction de distance conservée en rapide, de 0 à 1. Par défaut 1. Une valeur de 0 supprime le trajet de la phase et conserve `rush_play_s`. |

Choisir `distribution` pour toutes les phases ajustables. En mode `time`, les poids répartissent les secondes de déplacement normal. En mode `distance`, ils répartissent la longueur. Les phases fixes restent hors du partage. Pour un raccourci de longueur absolue connue, isoler la section concernée dans une phase fixe et lui donner la fraction réellement parcourue.

## Interpréter le calcul

La variable `allocation` totalise le trajet ajustable en secondes ou en unités de longueur selon `allocation_unit`. Chaque phase ajustable en reçoit sa part proportionnelle. En mode `time`, multiplier les secondes reçues par la vitesse normale pour obtenir la distance. Dans les deux modes, le temps rapide vaut la distance multipliée par `rush_fraction` et divisée par `rush_speed`.

- `base` additionne toutes les actions et les déplacements fixes avant répartition.
- `bounds` indique les allocations requises séparément en découverte (`main_min`), en hypothèse basse (`low_min`) et en rapide (`rush_min`), puis le plafond (`main_max`).
- `minimum` applique la plus forte des trois exigences. `maximum` applique le plafond. Ces deux scénarios donnent les distances, les temps de déplacement et les durées actives par phase et au total. Les bornes de chaque phase évoluent ensemble selon les poids choisis.
- `margins` donne les marges globales en secondes. Pour les minima, soustraire la cible au temps prévu. Pour le maximum, soustraire le temps prévu à la cible. Une marge négative signale une contrainte manquée.

Le code 0 (`within_model`) indique qu’une répartition satisfait les hypothèses. Le code 1 (`review`) indique une incompatibilité. Les deux scénarios peuvent alors être inversés, ou une borne valoir `null` si elle est impossible. Le code 2 signale une entrée invalide.

| Signal | Enquête |
| --- | --- |
| `MAIN_TOO_LONG` | Les actions et les distances fixes dépassent déjà le plafond. Vérifier les chevauchements et le découpage en missions. |
| `MAIN_SHORT` | Même le maximum prévu reste trop court en découverte. Examiner les phases figées. |
| `LOW_SHORT` | Le minimum dépend d’actions longues. Rejouer la résolution courte et identifier les décisions qui manquent. |
| `RUSH_SHORT` | Le trajet rapide passe sous le minimum. Vérifier les accès, les objectifs sautés et la fraction coupée. |

Le modèle suppose des vitesses, budgets d’action et fractions constants dans tout l’intervalle. Si une nouvelle distance change les rencontres ou la vitesse de pointe, refaire le calcul. Une borne de zéro ne garantit aucun espace pour jouer. Vérifier les portées, rayons de virage, sauts et zones constructibles dans le moteur. Pour une activité entièrement stationnaire, travailler aussi les [choix et états accessibles](choix.md).

Répartir la distance entre des décisions, des transitions lisibles et des respirations justifiées. Écarter les allers-retours vides, les attentes forcées et les ralentissements artificiels. Après construction, confronter le [parcours réel](audit.md) aux hypothèses puis chronométrer de vraies parties.
