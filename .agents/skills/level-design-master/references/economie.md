# Tester un scénario de construction ou de cartes

Rejouer les transactions qui permettent de progresser. Relever les règles dans le jeu, ses données ou sa bible. Conserver la version, la difficulté et la graine éventuelle avec le relevé. Pour simuler une proposition, la désigner comme hypothèse.

Depuis le dossier du skill, exécuter avec Python 3.9 ou plus récent.

```sh
python scripts/economy.py assets/builder.json
python scripts/economy.py assets/cards.json --json
```

Copier un exemple dans le projet pour préparer chaque essai. Passer son chemin à la place du fichier d’exemple. Les deux exemples sont fictifs.

## Renseigner un scénario

| Champ JSON | Règle |
| --- | --- |
| `name`, `source` | Nom et origine. Utiliser `design` pour un scénario prévu ou `trace` pour une séquence observée. |
| `initial` | Déclarer toutes les ressources en entiers positifs ou nuls, y compris les stocks vides, cartes, états et emplacements. Convertir les valeurs fractionnaires en unités entières cohérentes. |
| `limits` | Plafonds facultatifs par ressource. Un dépassement refuse toute la transaction. Si le jeu perd le surplus, modéliser le gain réellement conservé. |
| `actions` | Dictionnaire indexé par nom. Pour chaque action, renseigner au besoin `needs`, `cost` et `gain` sous forme de quantités entières strictement positives. Imposer une modification de stock. |
| `sequence` | Liste ordonnée des actions, répétitions autorisées. Inscrire aussi les événements automatiques et adverses pertinents. |
| `goal` | Quantités minimales positives exigées à la fin de la séquence. |
| `observed` | Uniquement pour `trace`. Après chaque action, fournir un objet avec au moins une quantité réellement relevée. Seules les clés présentes sont comparées. |

Vérifier ensemble les seuils `needs` et les coûts `cost` sur le stock avant l’action. Seuls les coûts sont retirés. Appliquer ensuite les gains. Pour exiger qu’il reste deux ouvriers après en avoir dépensé un, demander trois ouvriers dans `needs` et un dans `cost`. Pour représenter une place occupée, dépenser un emplacement libre, puis le rendre lors de la démolition. Pour limiter un pouvoir à un usage par tour, dépenser un jeton et le restituer au début du tour suivant.

## Essayer les mauvais choix

- **Construction.** Dans `builder.json`, remplacer la séquence par `["construire_maison", "construire_scierie"]`. La maison laisse deux bois sur les quatre demandés. La coupe dépend de la scierie. Vérifier si le jeu offre réellement un démontage ou une collecte de secours. Si le joueur doit pouvoir se reprendre, prévoir une récupération, en mesurer le coût et retester les deux ouvertures. Vérifier aussi que les trois parcelles sont constructibles et reliées.
- **Cartes.** Dans `cards.json`, tenter `riposter` en premier. La parade reste disponible. Après celle-ci, la résolution adverse ouvre une brèche et rend assez de mana pour la riposte. Tester aussi la perte de la carte, une limite de mana de deux et une attaque différente. Séparer chaque tirage ou réaction adverse dans un scénario. En jeu, vérifier que les fenêtres de réponse et les cibles sont compréhensibles.

## Interpréter le rapport

Lire `steps` pour les stocks simulés et les actions devenues légales, puis `available` pour les possibilités finales et `missing` pour l’écart à l’objectif. Une action disponible peut relever de l’adversaire ou du système. Arrêter la comparaison à la première action refusée ou à la première divergence avec une trace.

| Signal | Interprétation |
| --- | --- |
| `BLOCKED` | Prérequis manquant, coût trop élevé ou plafond dépassé. La transaction est annulée. |
| `NO_MOVE` | L’objectif reste incomplet et aucune action du catalogue n’est possible dans cet état. Vérifier les règles ou événements absents du modèle. |
| `GOAL_MISSED` | Toutes les actions ont été exécutées et le stock final reste insuffisant. |
| `TRACE_MISMATCH` | Le stock simulé diffère du relevé fourni. Vérifier l’ordre des effets et les bonus implicites. |

Le code 0 valide uniquement la séquence fournie dans le modèle, 1 signale un écart et 2 une entrée invalide. Ce test ne cherche pas toutes les stratégies, ne calcule pas les probabilités de tirage et ne mesure aucune durée. Contrôler séparément le placement, les temps de production, la difficulté et l’équilibre en partie.
