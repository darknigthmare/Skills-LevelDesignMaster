# Relire une traversée jouée

Le [journal de navigation](../scripts/logbook.py) mesure ce que le pilote a effectivement parcouru et les interventions qu’il a terminées. La durée annoncée provient de la mission. Les contrôles automatiques montrent des trajets rapides possibles. Seules des premières parties de nouveaux joueurs renseignent la durée d’une découverte humaine.

## Recueillir puis contrôler

Depuis le dossier contenant `scripts`, générer la traversée. Ouvrir le fichier HTML puis exporter son relevé après la partie. Les essais automatiques ont leur propre export.

```sh
python scripts/voyage.py assets/voyage.json --html essai.html
python scripts/logbook.py assets/voyage.json journal-traversee.json
python scripts/logbook.py assets/voyage.json journal-simulations.json --json
python scripts/logbook.py assets/voyage.json journal-traversee.json --sessions-dir lots
python scripts/sessions.py lots/sessions-001.json
```

Utiliser le même [manifeste](../assets/voyage.json), la même mission et les mêmes graines que pour la page jouée. Aucun navigateur ou serveur n’est nécessaire à la relecture Python. Le code de sortie vaut 0 pour un lot conforme aux seuils contrôlés, 1 pour un déficit ou un format sans arrivée et 2 pour une entrée invalide ou une erreur de fichier. Un dossier d’export doit être nouveau. Les lots restent exploitables lorsqu’une durée est insuffisante.

## Distinguer les chronomètres

| Mesure | Composition | Contrôle |
| --- | --- | --- |
| `main_ms` | Pilotage et intervention des étapes `main`, `escape` et `unlock` | Une découverte achevée doit atteindre `min_main_s`, même si des détours ont allongé la session |
| `optional_ms` | Pilotage et intervention des annexes `side:…` | Séparés du principal, y compris si une annexe ouvre un raccourci |
| `active_ms` | Principal plus annexes | Toute partie terminée doit atteindre `min_fast_s`, quel que soit le profil |
| `other_ms` | Temps hors jeu consignés | Exclus des deux planchers |
| `replay_ms` | Temps passé à regagner une position déjà atteinte | Exclu des deux planchers |
| `elapsed_ms` | Temps actif, reprises et autres temps consignés | Ne garantit pas la durée murale totale |

Le pilote enregistre les sections achevées. Les pauses et l’inactivité prolongée sur une intervention au-delà de 12 secondes sans entrée ne comptent pas comme travail actif. Un abandon ne mesure que le préfixe terminé. Une section inachevée n’est jamais extrapolée. Dans le fichier brut, `move_ms` inclut les reprises. Le rapport en déduit `replay_ms` avant de vérifier les seuils. Si un journal omet ce champ malgré une reprise, le contrôleur déduit une borne haute et signale `replay_estimated`. La conversion vers les sessions regroupe ces reprises après chaque escale.

Les diagnostics `LOG_FAST_SHORT` et `LOG_MAIN_SHORT` indiquent le manque par partie. `LOG_UNFINISHED` indique qu’aucune partie d’un format soumis n’est arrivée. Les médianes de `groups` séparent format, profil et provenance, sur les seules arrivées. Une réussite très longue ne masque donc pas un autre passage trop court.

## Réparer le bon secteur

Sur la démo de 20 min, le témoin direct automatise un détour de 17,3 s et finit en 287,45 s actives. Le plancher de 520 s laisse un manque de 232,55 s. L’essai automatique du parcours principal prend 576,467 s pour un plancher de découverte de 1 170 s. Un solveur instantané peut valider une énigme avec plusieurs commandes sans lui consacrer de temps simulé. Ces valeurs n’estiment donc pas le temps de réflexion d’un joueur.

Dans `attempts[].sectors`, lire les différences en millisecondes prévues moins observées. Un nombre positif correspond à une durée prévue qui n’a pas été jouée.

- `move_gap_ms` compare le pilotage au trajet choisi à vitesse normale, ou à vitesse rapide pour le profil direct. La proposition arrondit chaque traversée à la seconde supérieure.
- `work_gap_ms` compare l’intervention à la durée prévue pour cette variante. Le modèle direct divise cette estimation par deux, arrondie à l’entier inférieur avec un minimum d’une seconde pour une action non nulle.
- `gap_ms` additionne ces deux écarts. `main_gap_ms` compare à la voie normale de l’escale, même après une variante plus courte. Ce dernier écart est absent pour une annexe.
- Rejouer d’abord le secteur qui explique le plus gros écart. Si le chenal est trop direct, tester des choix de navigation lisibles. Si l’intervention se règle immédiatement, examiner la décision proposée et les conséquences de la réussite. Mesurer à nouveau sur le même format. Une attente ajoutée resterait hors des seuils.

## Contrat et limites

L’appel Python est `logbook.audit(voyage.assemble(path)["course"], report)`. Le journal contient `name`, `build`, `version` identiques à ceux du parcours et une liste `attempts`. Chaque partie possède un `id` unique, le format `minutes`, un `profile` parmi `direct`, `discovery` et `exploration`, une `source` parmi `bot`, `author` et `new_player`, un `outcome` valant `completed` ou `abandoned`, puis le tableau ordonné `log`. L’export personnel de la page déclare un auteur en découverte. Ne déclarer un nouveau joueur que pour une première partie documentée. Ne pas requalifier un essai automatique.

Chaque ligne indique `id`, `variant`, `move_ms`, `work_ms`, `other_ms`, `turns`, `contacts`, `impacts`, `resets`, `hints` et `hull`. Les compteurs et durées sont des entiers non négatifs. Le contrôle vérifie notamment les accès de [Sea.options](../scripts/voyage_engine.js), les passages obligatoires, les bornes de vitesse et les reprises, la cohérence de la coque de 1 à 4 et l’horloge du treuil automatique. Une annexe n’est disponible qu’après son escale, une seule fois, avant de poursuivre. L’accès `unlock` exige la récompense correspondante. Le journal ne contient ni trajectoire image par image ni séquence complète de boutons. Une cohérence numérique ne prouve ni l’identité du joueur ni l’authenticité d’un enregistrement.

Limites par fichier de 1 à 5 000 parties et 50 000 lignes au total. Le résultat `sessions` fournit des documents pour [sessions.py](../scripts/sessions.py), séparés par format, provenance et profil. Chaque étape terminée devient un intervalle avec une validation finale. Les autres temps enregistrés sont regroupés sous `wait` faute de détail. Les abandons sans étape achevée restent dans le journal seul. Le contrôle des intervalles ne remplace pas le plancher rapide de navigation, qui prend en compte le prix des annexes.
