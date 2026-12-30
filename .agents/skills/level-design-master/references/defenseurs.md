# Placer une défense autour d’un chemin praticable

Partir des lieux qu’un groupe doit surveiller et de ce que le joueur peut faire après le premier signal. Tracer une traversée réelle en incluant l’approche et la sortie. Reporter les murs, les meubles opaques et les emplacements à laisser libres. Définir un rôle par comportement attendu. Une route qui exige une pause au milieu d’un combat peut se tester en deux séquences.

```sh
python scripts/defenders.py assets/defenders.json --json
```

## Lire la proposition

Dans le [dépôt fluvial](../assets/defenders.json), le joueur traverse 17 cases. Un guetteur placé en [8, 10] regarde vers le haut. Il voit les étapes 5 à 11. Un garde en [10, 4] regarde en diagonale vers le bas à droite et voit les étapes 11 à 13. La première alerte possible arrive à la sixième case, d’indice 5. La pression atteint 3 seulement à l’étape 11. Leurs coûts de 2 et 3 utilisent le budget de 5.

Dans une copie de l’exemple, réduire `max_pressure` à 2. Le guetteur passe en [7, 10] et son dernier tir possible arrive à l’étape 10. Le garde intervient ensuite. Vérifier si la rupture convient au joueur, notamment s’il ne peut pas changer d’abri instantanément. Ramener le budget à 4 donne `NO_DEFENSE` car les deux rôles obligatoires coûtent 5 au minimum.

## Préparer les données

| Champ | Interprétation |
| --- | --- |
| `grid` | Grille rectangulaire de chaînes. `#` et `F` désignent un mur ou un meuble opaque. `.` indique un sol disponible. `=` préserve un passage et `D` une porte ouverte. Ces deux dernières cases restent traversables et transparentes. |
| `route` | De 2 à 256 positions [x, y] en cases depuis le coin supérieur gauche, x vers la droite et y vers le bas. Chaque pas rejoint une case voisine par un côté. Le trajet peut revenir sur ses pas. |
| `budget` | Coût maximal de l’effectif entier. Les coûts et poids de rôle sont des entiers positifs à étalonner dans le jeu. |
| `max_pressure` | Somme maximale des poids adverses qui couvrent une même étape. |
| `safe_steps` | Nombre de premières cases du trajet sans exposition, au moins une. Inclure l’arrivée, la lecture des lieux et le temps pour décider. |
| `min_spacing` | Distance minimale entre les centres de deux adversaires en cases, au moins 1. |
| `min_first_gap` | Écart minimal entre les indices de deux premières alertes. Facultatif, 0 par défaut. |
| `min_exposed` | Nombre minimal d’étapes exposées, même si plusieurs adversaires couvrent chacune. Facultatif, 1 par défaut. |

Conserver `name` pour identifier la pièce et `roles` pour ses défenseurs. Chaque rôle comporte les champs suivants.

- `count` contient le minimum, la cible puis le plafond. Le minimum et le plafond sont impératifs. La recherche minimise la somme des écarts absolus aux cibles.
- `cost` est dépensé pour chaque adversaire placé. `weight` s’ajoute à la pression à chaque étape couverte.
- `range` indique la portée depuis le centre de la case et `fov_deg` l’ouverture complète du cône, jusqu’à 360°. Les deux limites sont incluses.
- `first_pct` donne deux pourcentages entiers inclusifs pour la première case exposée. L’étape i correspond à 100 × i / (nombre de cases du trajet − 1). Garder une plage assez large pour inclure au moins un indice entier.
- `hold_steps` impose un nombre minimal d’étapes consécutives visibles à partir du premier contact, 1 par défaut. `facings` autorise une à huit orientations entières de 0 à 359°. Par défaut, la recherche essaie les huit directions par pas de 45°. La droite vaut 0°, le bas 90°, la gauche 180° et le haut 270°.

## Examiner le résultat en jeu

La recherche affecte les défenseurs aux cases `.` accessibles depuis le départ, hors du parcours. Elle écarte les orientations hors fenêtre et les tirs qui touchent un mur ou un meuble, même par le coin. Elle évite de placer un allié sur les lignes de tir retenues. À effectif équivalent, elle explore en priorité les premières expositions proches du centre de la fenêtre, puis les cônes couvrant le plus d’étapes. Ces préférences départagent les essais. Seul l’écart total aux effectifs cibles fait l’objet d’une optimisation globale.

Avec `solved` vrai, lire les `placements`, le coût, les effectifs et `deviation`. Dans chaque poste, `at` et `yaw_deg` donnent la position et l’orientation. `visible_steps` liste les indices exposés. `pressure` conserve la pression de chaque étape et `first_danger` l’indice de la première menace. Si `solved` est faux, les tableaux vides et les pressions à zéro ne décrivent aucune défense valide.

- `NO_DEFENSE` indique que les possibilités du modèle ont été épuisées. Examiner `spots` par rôle et les rejets dans `rejected`. `blind`, `entry`, `window` et `hold` signalent des orientations sans cible, trop précoces, hors plage ou trop brèves. `spacing`, `gap`, `ally` et `pressure` signalent des conflits entre postes. Ces compteurs portent sur les essais de recherche.
- `DEFENDER_LIMIT` laisse la faisabilité ouverte. Découper la pièce ou préciser les orientations. Le budget `max_states` vaut 30 000 par défaut, jusqu’à 200 000. Limiter la grille à 128 cases par axe, huit rôles et seize postes cumulés au plafond. Le produit surface × longueur du trajet est borné à 64 000, et ce produit multiplié par le nombre de rôles à 160 000.

La simulation porte sur des postes fixes et des échantillons au centre des cases. Un garde en poursuite, un battant ouvert, une position accroupie, une pente ou un changement de hauteur peuvent modifier la menace. Installer la proposition dans la scène puis vérifier les [lignes de vue](visibilite.md), les [abris](abris.md), les [patrouilles](patrouilles.md) et les [renforts](vagues.md). Tester le même dispositif sur un autre chemin et à vitesse maximale avec les adversaires réellement actifs. Dans une scène 3D, conserver les hauteurs et traduire les angles de la grille dans les axes du moteur.
