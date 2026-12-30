# Proposer une implantation sur des emplacements choisis

Partir d’une zone jouable dans un état donné. Faire relever les points candidats par l’éditeur ou le générateur. Chaque position correspond à un usage réel du lieu. Un guetteur a besoin d’un poste, une personne au travail de son outil et une palette de la place nécessaire pour la déplacer. Garder hors du catalogue les objets impossibles à placer dans cette phase.

Depuis le dossier du skill, lancer avec Python 3.9 ou plus récent.

```sh
python scripts/staging.py assets/staging.json --json
```

Le [quai de relève](../assets/staging.json) réserve la traversée, le refuge, le départ et le débattement de la grue. L’armoire est fixée au mur. Le technicien doit rester près d’elle. Deux vigiles espacés couvrent des postes différents. La rampe et la guérite correspondent à deux possibilités de la même ronde. Les occuper ensemble créerait un doublon. Le plan proposé utilise six emplacements et deux aspects de palette.

## Déclarer les choix

- Reprendre `name`, `unit`, `dimensions` et `catalog` du [plan de population](population.md). Les emprises sont des boîtes alignées sur les axes, centrées sur `at`, en deux ou trois dimensions. Le `kind` de chaque famille vaut `prop`, `ally`, `enemy` ou `resource`. Déclarer dans `places` les lieux compatibles avec son usage. Pour une dépendance, ajouter `near` avec `family` et `max_gap`. Il faut un autre objet de cette famille à cette distance au plus entre les deux emprises.
- Dans `zone`, fournir `place`, `bounds`, `spawn`, `body` et `routes`. Ajouter `forbidden` pour protéger les accès, volumes animés, zones d’interaction et objets persistants. Renseigner `combat` si le catalogue propose des ennemis. Les autres paramètres suivent le [contrat des zones](population.md). Tous les itinéraires indiqués restent libres. L’outil remplit lui-même `items` et `budgets`.
- Dans `quotas`, fournir pour chaque rôle du catalogue un triplet entier `[minimum, cible, plafond]`. Des triplets par famille sont possibles en complément. Un minimum de zéro autorise l’absence. Le plafond s’applique même à une affectation fixe. Les totaux reflètent une phase simultanée. Pour une relève, tester séparément chaque phase et leur chevauchement.
- Nommer chaque position de `slots`. Donner son centre `at` et la liste `accepts` des familles autorisées. Vérifier le support, le dégagement, la fonction et la vue avant d’enregistrer cette liste. Utiliser `fixed` pour verrouiller une famille acceptée. Donner le même texte `exclusive` aux positions qui ne doivent jamais être retenues ensemble. La rotation facultative `yaw_deg` entre 0 inclus et 360 exclu sert à la pose dans le moteur. Fournir l’emprise après rotation dans `size`, quitte à séparer les orientations en deux familles.
- `gaps` admet des objets de forme `{"a":"vigile","b":"vigile","min":6}`. La distance minimale s’applique entre les bords des emprises et fonctionne dans les deux sens. Sans cette règle, le contact bord à bord est autorisé. Les volumes ne peuvent jamais se chevaucher.
- `variants` associe une famille à une liste d’aspects d’emprise équivalente. `seed` est un entier qui fait varier l’ordre de départage et l’aspect attribué à chaque exemplaire. Garder une graine stable pour rejouer l’implantation. Des contraintes fortes peuvent imposer les mêmes positions pour plusieurs graines.

## Examiner le résultat

`items` fournit la famille et la position par identifiant de scène. `appearance` donne la variante et l’orientation. `population` fournit le document complet réutilisable dans `population.py`. Cette vérification est aussi exécutée sur la proposition. Examiner `excluded` pour les positions incompatibles et `conflicts` pour les causes de rejet rencontrées pendant la recherche. Les nombres de conflits comptent les branches rejetées, plusieurs branches pouvant concerner le même emplacement.

La recherche privilégie les choix proches des cibles et explore d’autres répartitions si nécessaire. Elle minimise la somme des écarts absolus aux cibles déclarées, avec un terme par rôle et par famille renseignée. Les bornes minimales et maximales restent obligatoires. `deviation` vaut zéro quand toutes les cibles sont atteintes. Une valeur positive peut rester conforme. `counts` inclut les quantités nulles.

- Code 0 pour une implantation vérifiée et optimale au regard du critère déclaré. `complete` indique que la recherche a conclu, y compris si elle s’arrête dès un écart nul.
- Code 1 pour un problème de structure, une impossibilité prouvée (`NO_LAYOUT`) ou une exploration partielle (`SEARCH_LIMIT`). Quand la limite est atteinte, une proposition éventuellement présente est provisoire. `items` à `null` signifie qu’aucune proposition n’est disponible. `items` à `{}` décrit une zone volontairement vide.
- Code 2 pour des données illisibles ou invalides. Garder au plus 32 familles et 128 positions par zone. `max_states` vaut 25 000 par défaut et peut aller de 1 à 100 000. Sur un grand secteur, découper par usages et protéger les frontières communes dans `forbidden`.

Commencer par déplacer une position incompatible ou ouvrir un site mieux justifié. Vérifier chaque pose dans la scène réellement chargée. Tester l’ouverture des portes, les trajectoires des PNJ, les [lignes de vue](visibilite.md), la [couverture du sol](couverture.md) et les [attaques simultanées](rencontres.md). Conserver le fonctionnement des objets persistants et des sauvegardes. Une optimisation de quantités ne juge ni l’identité du lieu ni l’équité de la rencontre.
