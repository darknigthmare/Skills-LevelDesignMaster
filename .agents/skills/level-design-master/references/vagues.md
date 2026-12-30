# Composer les renforts selon les accès et les survivants

Le joueur a besoin de lire d’où arrivent les ennemis, de comprendre leurs rôles et de conserver une réponse. Prévoir des entrées cohérentes avec la fonction du lieu. Écarter d’abord les points visibles en train d’apparaître, les passages occupés par un objectif et les sorties qui privent le joueur de tout repli. Utiliser les [emplacements](implantation.md) pour connaître les capacités admissibles.

```sh
python scripts/waves.py assets/waves.json --json
```

Dans [la fonderie](../assets/waves.json), trois groupes de trois automates entrent à 0, 7 000 et 10 000 ms. À la relève, le gardien de la première vague occupe encore la forge. À 10 000 ms, il sort du calcul pendant que trois automates de la digue arrivent. Les trois éclaireurs de la relève restent actifs. Neuf instances au total donnent un maximum simultané de six et un pic de pression de huit.

## Fournir les contraintes

- `max_active` limite le nombre d’acteurs simultanés sur l’ensemble de la scène. `max_pressure` borne leur pression, somme des effectifs multipliés par les poids de rôle. Les deux limites sont indépendantes. Les justifier avec les performances du jeu, le temps de réaction et les essais de difficulté.
- Dans `roles`, indiquer `weight` et `duration_ms`, entiers positifs. Le poids traduit la pression par rapport à une menace de référence. Une unité reste présente de son apparition incluse à la fin de sa durée exclue. Pour simuler des survivants plus tenaces, séparer les rôles selon leur durée observée et relancer aussi le cas où le joueur met davantage de temps à agir.
- Dans `zones`, fixer `max_active` et, si nécessaire, `max_pressure` pour chaque secteur. Une même scène peut compter un plafond global de huit points et une zone étroite limitée à quatre.
- Chaque entrée de `entries` est attachée à une `zone`. `accepts` liste les rôles qui peuvent l’emprunter. `capacity` limite le nombre de nouveaux arrivants au même instant, y compris si plusieurs groupes partagent cette entrée. `cooldown_ms` impose le délai minimal avant une nouvelle utilisation à un instant distinct. Tenir compte de l’animation du sas, de l’espace pour sortir et du déplacement des premiers arrivants.
- La liste `waves` décrit l’ordre scénaristique des renforts. Chaque `id` est unique. Donner sa `zone` et ses `starts_ms` possibles, en millisecondes absolues entières. Deux départs simultanés sont autorisés. `total` et chaque ligne de `roles` donnent trois entiers dans l’ordre minimum, cible, plafond. Le minimum global de la vague vaut au moins un. Un minimum de rôle à zéro permet de le supprimer si la scène le justifie.

## Lire la proposition

Le calcul cherche d’abord à minimiser la somme des écarts absolus aux effectifs cibles, sur les rôles et les totaux de chaque vague. À égalité, il préfère le plus petit pic de pression, puis répartit les arrivées en minimisant la somme des carrés des effectifs par entrée et par instant. Le dernier départage minimise la somme des heures d’apparition. Les horaires ne peuvent jamais inverser l’ordre déclaré.

`schedule` donne les heures, les rôles et les affectations. Les valeurs `active` et `pressure` de chaque ligne incluent les groupes déjà programmés à cet instant. Pour lire tous les groupes simultanés ensemble, consulter `windows`. Deux plafonds différents peuvent être atteints à des instants distincts.

Réduire `max_pressure` à 1 pour reproduire `NO_WAVE_PLAN`. Même la première composition minimale exige un éclaireur et un gardien de poids trois. Vérifier les motifs de refus dans `rejected`. Ce sont des comptes de branches écartées lors de la recherche. Tester une autre entrée, un autre horaire ou une relève plus légère en préservant les fonctions indispensables.

`SEARCH_LIMIT` indique une recherche interrompue. La meilleure proposition trouvée peut être incomplètement optimisée. Si aucune proposition n’a été trouvée, la faisabilité reste inconnue. La limite `max_states` vaut 50 000 par défaut et peut atteindre 200 000. Prévoir jusqu’à 16 vagues, 16 horaires par vague, 12 rôles, 12 zones et 16 entrées. Chaque groupe accueille au plus 64 acteurs.

## Vérifier la rencontre dans le jeu

Transférer `encounter_waves` dans le champ `waves` du [contrôle de rencontre](rencontres.md). Relier chaque attaque à l’identifiant du groupe correspondant et ajouter signaux, réponses, énergie et récupération. Vérifier également la [circulation](circulation.md) au débouché du sas. Le modèle ne simule ni les déplacements entre secteurs, ni les dégâts, ni les attaques. Si une porte s’ouvre uniquement après un objectif ou si l’arrivée dépend d’un événement aléatoire, rejouer les différents horaires dans des scénarios séparés.
