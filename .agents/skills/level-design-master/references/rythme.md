# Quand le joueur doit-il prendre une décision ?

Dans un niveau trop condensé, le joueur repère les trois objectifs depuis l’entrée, les active à la suite et traverse ensuite un espace vide. Mesurer séparément la durée, la répartition des décisions et la pression. Faire un relevé de découverte puis un autre avec les raccourcis connus. Garder deux documents si les routes diffèrent.

```sh
python scripts/pacing.py assets/pacing.json --json
```

Le [port](../assets/pacing.json) utilise les neuf liaisons du [plan](../assets/after.json). Le joueur choisit 14 fois en 24 minutes actives. L’intervalle le plus long va de 748 à 900 s. La première question à poser sur cette portion est ce que le joueur observe pendant la baisse des eaux. Un moment de calme peut rester utile sans nouvelle commande.

## Relever la partie

1. Désigner le mode, la route et le profil dans `name`. Pour la [revue](revue.md), `match_route` peut prendre `main`, `rush` ou `explore`. Séparer chaque traversée, sans relance ni branche facultative ajoutée après coup.
2. Inscrire les `phases` dans l’ordre avec un `id` unique, `active_s` et éventuellement `passive_s` en secondes entières. Mettre les chargements et attentes forcées à part. Les 8 s du bac ne prolongent aucun répit actif.
3. Noter `intensity` de 0 à 5. À 0 ou 1 on peut s’orienter sans urgence, à 2 ou 3 on surveille plusieurs contraintes, à 4 ou 5 il faut répondre immédiatement. Justifier chaque changement par ce que voit ou risque le joueur. Calibrer cette échelle avec les testeurs.
4. Dans `decisions`, noter `at_s` sur l’horloge active à partir de zéro, avant la fin, et `verb`. Conserver un vocabulaire stable. Compter une décision si le joueur peut réellement modifier le trajet, le coût ou le danger. Trois tirs de la même rafale restent une action. Deux choix simultanés restent distincts.

## Ajuster les limites avec un niveau de référence

| Paramètre de `targets` | Ce qui déclenche le signal | Essai de correction |
|---|---|---|
| `max_gap_s` | `LULL` entre deux décisions, début et fin compris | Avancer le point où le joueur peut changer de rive et mesurer si le choix reste lisible. |
| `window_s` et `max_in_window` | `BURST` dans une fenêtre glissante de largeur fixée, borne droite exclue | Donner une vue du treuil avant l’attaque et rendre la commande utilisable plus tard. |
| `max_peak_s` | `PLATEAU` quand les phases fortes contiguës dépassent le plafond | Faire cesser une menace au changement d’objectif. Découper la phase en deux sans modifier la pression ne suffit pas. |
| `min_rest_s` | `NO_REST` si aucun répit continu assez long ne sépare deux pics | Rendre le palier sûr et laisser préparer une réponse. Deux pauses coupées par une poursuite ne s’additionnent pas. |
| `max_repeat` | `ROUTINE` si le même motif de 1 à 4 verbes revient trop de fois de suite | Introduire un coût ou un usage différent du mécanisme. Vérifier si la répétition sert l’apprentissage. |

Les seuils sont inclusifs. En abaissant `max_gap_s` à 151, le port signale le passage de 152 s. Relancer avec les limites du projet après chaque modification. Utiliser aussi les [lignes de vue](visibilite.md) pour savoir si une série de choix théoriquement espacés se résout en fait depuis le même abri. Une séquence de verbes ne révèle ni la qualité d’une énigme ni l’intention du joueur.
