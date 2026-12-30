# Rencontres en temps réel

Compléter l’audit spatial de `population.py` lorsqu’une vague, un danger ou un boss peut coincer le joueur. Étudier une fenêtre de combat à la fois, depuis une position et une difficulté identifiées. Pour un jeu sans réaction en temps réel, garder les règles de son système de tours ou d’économie.

Depuis le répertoire du skill, avec Python 3.9 ou ultérieur, lancer la commande suivante.

```sh
python scripts/encounters.py assets/encounters.json --json
```

Le [plan du quai](../assets/encounters.json) est fictif. Il illustre le format. Les seuils doivent venir du projet.

## Construire les données depuis le jeu

1. Rejouer l’arrivée par chaque accès important. Relever les temps depuis un même instant zéro. Conserver une trace avec arme lente, faible réserve et éliminations tardives. Refaire une trace pour les raccourcis et les options d’accessibilité qui modifient les délais.
2. Compter les ennemis **capables d’exercer une pression** à cet instant. Séparer les rôles ou les arrivées différées. Calibrer leurs poids relatifs sur des essais comparables. Un tireur qui verrouille la sortie peut peser davantage que deux poursuivants hors de portée. Si le jeu n’a qu’une limite de simultanéité, utiliser le poids 1 partout.
3. Relever le premier signal réellement perceptible depuis la caméra concernée. Vérifier son, contrastes et lisibilité malgré les effets. Mesurer le délai de réaction avec les périphériques visés. Inclure la latence une seule fois.
4. Pour une fuite, chronométrer le trajet praticable jusqu’au couvert avec virage, accélération, collision et largeur utile. Vérifier que l’abri coupe bien la ligne de tir ou les dégâts de zone. Pour une parade, mesurer l’entrée en protection et le temps avant la prochaine action. Supprimer des possibilités tout trajet irréalisable depuis cet état de jeu.

## Contrat JSON

Chaque identifiant est un texte non vide et unique dans sa table. Toutes les valeurs numériques sont des entiers positifs ou nuls. Les durées et dates sont en millisecondes. Les champs supplémentaires sont refusés.

| Champ | Sens |
|---|---|
| `name` | Nom de la rencontre et variante testée. |
| `reaction_ms`, `energy` | Délai de réaction commun et réserve de départ, sans recharge. |
| `max_pressure` | Somme pondérée maximale admise à chaque instant. L’égalité est admise. |
| `min_rest_ms` | Facultatif. Temps minimal sans ennemi actif avant chaque nouvelle arrivée après la première. Les groupes qui démarrent ensemble forment une seule arrivée. |
| `waves` | Au moins un groupe. Chaque entrée indique `start_ms`, `end_ms`, `count` et `weight`. Effectif et poids par ennemi strictement positifs. |
| `answers` | Réponses possibles. Chaque entrée indique `startup_ms`, `recovery_ms` et `cost`. Le tableau facultatif `blocked` liste les paires `[début, fin]` pendant lesquelles la réponse est impossible. |
| `attacks` | Impacts nommés. Chacun indique `wave`, `cue_ms` (ou `null` si aucun signal), `impact_ms` et `answers` (liste d’identifiants de réponses). Un objet vide limite l’étude à la pression. |

Dans une vague, l’effectif agit du début inclus à la fin exclue. Ajouter ensemble `survivors` (entre 1 et l’effectif) et `until_ms` (après la fin) pour prolonger la présence de ce sous-groupe. Chaque impact doit tomber pendant la présence du groupe, prolongation comprise. Le signal peut précéder l’arrivée. Toute superposition apparaît dans `windows` avec les effectifs encore actifs. Un chevauchement n’est une anomalie que si une contrainte du projet est dépassée.

## Interpréter le résultat et corriger

Une réponse commence à `impact_ms - startup_ms`, au plus tôt à `cue_ms + reaction_ms`. Elle doit rester praticable jusqu’à l’impact inclus. Chaque blocage inclut son début et exclut sa fin. Le joueur peut percevoir un signal pendant la récupération précédente, mais doit avoir récupéré pour commencer la réponse suivante. Plusieurs impacts simultanés exigent **une même action** qui les couvre tous, facturée une seule fois. Distinguer par exemple `abri_nord` et `abri_sud` si les tirs arrivent de directions différentes.

Sur le quai, se mettre à l’abri dès 400 ms conserve les deux unités nécessaires à la parade de 1 650 ms. Une parade au premier impact semble possible, mais vide la réserve avant le tir. L’outil explore les enchaînements, en gardant la meilleure réserve pour chaque instant de disponibilité.

Pour éprouver un plan, modifier une seule valeur à la fois dans une copie de l’exemple.

| Essai | Anomalie attendue | Intervention à vérifier en jeu |
|---|---|---|
| Passer `grue.until_ms` à 4400 | `PRESSURE` à 5 de 4 000 à 4 400 ms et `REST` à zéro | Déclencher la relève selon le nombre réel de survivants et le répit demandé. |
| Passer `tir.cue_ms` à 1401 | `SHORT_CUE`, 1 ms manquante | Avancer le signal et ajouter une marge mesurée. |
| Passer `rafale.cue_ms` à `null` | `NO_CUE` | Rendre le signal perceptible depuis l’entrée latérale. |
| Passer `abri.blocked` à `[[5400, 5500]]` | `BLOCKED` | Déplacer le prop mobile ou ouvrir un second passage. |
| Réduire `pique.answers` à `["parade"]` | `ENERGY` | Rétablir une option gratuite qui fonctionne dans le décor. |

`NO_ANSWER` indique une liste vide. `CONFLICT` indique des réponses incompatibles au même instant. `RECOVERY` indique que le joueur est encore engagé trop tard pour agir. Décaler les attaques ou partager une échappatoire vérifiée. Après une erreur locale, corriger puis relancer pour examiner toute la séquence. La recherche globale s’arrête au premier enchaînement impossible.

La fonction `audit(plan)` et le mode `--json` renvoient `name`, `status`, `issues` (avec `code` et `detail`), `windows`, `peak_pressure` et `schedule`. Le témoin `schedule` contient les actions possibles, vaut `null` si aucune suite ne convient et `[]` si aucun impact n’est décrit. Un témoin peut coexister avec un dépassement de pression. Le code de sortie vaut 0 pour `within_model`, 1 pour `review`, 2 en cas d’entrée invalide (diagnostic sur la sortie d’erreur, `ValueError` pour un plan Python mal formé).

**Limites.** Le témoin suppose un joueur connaissant toute la séquence. Le modèle ne simule ni navigation, ni déplacement persistant après une esquive, ni durée d’invulnérabilité, ni tirage aléatoire. Si une réponse change les positions ou les attaques suivantes, tester séparément chaque variante avec ses propres choix autorisés. Pour une zone continue, vérifier aussi le maintien de la protection en jeu. Rejouer à l’aveugle et sur matériel cible avant de juger la rencontre lisible.
