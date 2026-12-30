# Où bâtir aujourd’hui pour pouvoir encore grandir ?

Projeter un quartier sur une grille à l’échelle de l’unité de livraison. Conserver les emprises réelles, les entrées de service et les accès déjà utilisés. Relever les limites du terrain dans la sauvegarde étudiée. Distinguer une première tranche immédiatement constructible d’un choix qui laisse assez de place et de voies pour la suivante.

```sh
python scripts/parcels.py assets/parcels.json --json
```

Le [marché des salines](../assets/parcels.json) dispose de dix cases constructibles. Le fournil en prend quatre, la future halle six. La première pose du fournil en `[1,1]` répartit les six cases restantes entre deux terrains disjoints. La proposition complète met le fournil en `[2,4]` à 180° et la halle en `[1,1]` à 90°. Les deux entrées de la halle, celle du fournil et l’embarcadère restent accessibles.

## Reproduire une extension bloquée

Dans une copie du fichier, ajouter `"at": [1,1]` à `build.fournil`. Relancer avec le chemin de cette copie. Le code 1 et `NO_EXTENSION` signalent une première tranche possible sans réserve utilisable. Garder la même surface et retirer cette contrainte pour comparer les accès des deux configurations. Si le fournil existe déjà en jeu, chercher une autre parcelle ou proposer un déménagement avec ses coûts et ses conditions.

## Relever les contraintes

- `rows` contient des lignes de même largeur, au plus 64 × 64 cases. `S` marque l’unique départ du livreur. `.` autorise marche et construction, `=` réserve la circulation, `#` bloque les deux. Représenter les bâtiments existants par leurs obstacles. Nommer leurs seuils extérieurs et les destinations à préserver dans `access`, jusqu’à 32 coordonnées `[x,y]`. L’origine `[0,0]` est en haut à gauche. Les abscisses croissent vers la droite, les ordonnées vers le bas.
- Décrire entre un et huit bâtiments dans chacune des tables `build` puis `expand`. Employer des noms distincts dans les deux tables et dans `access`. Le modèle ajoute les emprises de la deuxième tranche sans supprimer les premières. Pour tester une aile contiguë obligatoire, fixer les deux positions avec `at` et leurs rotations.
- `size` vaut `[largeur,hauteur]` avant rotation, en cases entières de 1 à 64. Renseigner une à huit entrées dans `entrances`. Chaque coordonnée désigne une case extérieure adjacente à un bord du rectangle, relativement au coin supérieur gauche. Pour une largeur de trois et une hauteur de deux, `[1,-1]` ouvre au nord et `[3,1]` à l’est. Toutes les entrées doivent rester accessibles. Plusieurs portes peuvent desservir la même case de circulation.
- `rotations` donne les angles autorisés en degrés dans le sens horaire parmi 0, 90, 180 et 270. Par défaut, seul 0 est autorisé. Les dimensions et les seuils tournent ensemble. Si `at` est renseigné, il fixe le coin supérieur gauche de l’emprise **après** rotation. Sans `at`, toutes les positions dans la grille sont candidates.
- `max_steps` fixe éventuellement la distance maximale de chaque accès depuis `S`. Un pas horizontal ou vertical coûte une unité. La desserte peut traverser toute case libre et se réorganiser entre les tranches. Utiliser `=` pour protéger une voie existante dont le tracé doit rester dégagé.

## Décider avec les résultats

`first` illustre la première tranche réalisable rencontrée. Pour construire, préférer `layout` qui réunit les deux tranches. Chaque bâtiment de `buildings` donne sa tranche, sa position, sa rotation, ses dimensions finales et ses entrées absolues. Dans `routes`, chaque accès fournit le nombre de pas `steps` et la suite de cases `path`, départ et arrivée inclus. Les accès restent vérifiés après chaque pose. Un chemin final reste libre si les bâtiments futurs sont encore absents.

La recherche suit l’ordre des bâtiments et des orientations déclarés, puis les lignes de haut en bas et les colonnes de gauche à droite. Elle revient sur une pose quand une entrée se retrouve condamnée ou qu’une tranche ultérieure ne tient plus. Elle s’arrête à la première implantation complète. Elle ne minimise ni les trajets cumulés ni les coûts de voirie. `rejected` compte les essais refusés pour emprise incompatible, seuil obstrué, chemin coupé ou détour excessif.

- `ACCESS` indique un défaut de desserte avant toute construction. `NO_BUILD` indique une première tranche impossible. `NO_EXTENSION` indique qu’aucune première tranche compatible avec la seconde n’a été trouvée après recherche complète.
- `max_states` borne les essais de pose de 1 à 100 000, avec 25 000 par défaut. Une deuxième limite fixe porte sur cinq millions de cases d’emprise ou de parcours examinées. Si `SEARCH_LIMIT` apparaît, `complete` vaut faux et les conclusions inconnues de `current_possible` ou `expandable` valent `null`. Réduire le quartier en protégeant les liaisons partagées. Le code 2 signale des données invalides.

Vérifier ensuite le [gabarit réel](grille.md), les virages, les croisements de véhicules et les temps de chargement dans le moteur. Ici le livreur tient sur une case et n’a aucun rayon de braquage. Mesurer les durées des allers et retours avant de les introduire dans la [chaîne de production](logistique.md).
