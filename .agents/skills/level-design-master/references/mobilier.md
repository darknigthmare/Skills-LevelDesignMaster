# Composer le mobilier autour d’un usage

Partir du travail que les personnages doivent accomplir. Dans la [loge d’entretien du téléphérique](../assets/furniture.json), un technicien reçoit les pannes par radio, prend les fusibles en réserve et répare une pièce sur l’établi. On peut déplacer un groupe complet sans laisser sa radio ou son étau en suspension.

```sh
python scripts/furniture.py assets/furniture.json --json
```

L’exemple contient un pupitre avec sa radio, deux rayonnages avec leurs boîtes et un établi avec étau, clé et bac. Ces quatre postes font dix objets au total. À chaque poste correspond une case d’usage distincte. Les trois portes et les allées restent accessibles. Adapter la quantité au nombre de postes de travail, au stock consommé entre livraisons et à la taille des supports disponibles. Pour une loge désaffectée, conserver les supports crédibles et choisir quels objets ont été emportés.

## Préparer la pièce

- Définir la taille d’une case à partir du gabarit en déplacement et de la place nécessaire pour interagir. Caler les positions sur la géométrie de la pièce, notamment les montants et les débattements. Choisir un niveau de sol à la fois.
- Dans `grid`, utiliser des lignes de même largeur. `#` représente un mur ou une case infranchissable, `.` un sol disponible, `D` une porte et `=` un passage ou un repère à garder accessible. Prévoir au moins une porte. Marquer explicitement toute la largeur des allées, les approches et les zones de manœuvre avec `=`.
- Un poste occupe une ou plusieurs cases de sol et réserve une case d’usage devant le meuble principal. Le solveur interdit mobilier et postes d’usage sur les cases `=` ou `D`. Il vérifie les accès par déplacements orthogonaux depuis la première porte après chaque pose, y compris pour les postes déjà installés. Une case d’usage reste traversable.
- `min_gap` fixe la distance minimale entre deux cases d’usage, calculée par la somme des écarts absolus en X et Y. Elle vaut 1 par défaut. Elle ne mesure ni le détour autour d’un obstacle ni la distance au bord du meuble.

## Écrire une recette

Dans `recipes`, nommer chaque fonction et renseigner une recette. Par exemple, cette paire peut équiper un poste de contrôle.

```json
{
  "contrôle": {
    "quota": [1, 1, 2],
    "wall": true,
    "use_x": 0,
    "rotations": [0, 90, 180, 270],
    "props": {
      "base": {"kind": "pupitre", "at": [0, 0], "size": [2, 1]},
      "radio": {"kind": "radio", "at": [0, 0], "size": [1, 1], "on": "base"}
    }
  }
}
```

- `quota` donne le minimum, la cible et le plafond en groupes complets. Le champ facultatif `total` au niveau du plan impose les mêmes trois valeurs sur le nombre d’objets, accessoires compris. Le solveur respecte les deux bornes de chaque fourchette. Il cherche d’abord le total le plus proche de la cible globale si elle existe, puis minimise la somme des écarts absolus aux cibles de groupes.
- `base` est le meuble principal. Chaque objet a un type `kind`, un pivot `at` et une taille `size` en cases entières. À l’angle zéro, le pivot se situe sur la case avant gauche de l’emprise vue sur le plan. La largeur s’étend vers +X et la profondeur vers −Y. Le devant pointe vers +Y, en bas de la grille. `base` est en `[0, 0]` dans le repère local. Les autres pivots sont relatifs à ce point.
- `use_x` choisit la colonne du meuble devant laquelle se tient le joueur, de zéro à la largeur moins un. Le poste correspondant est en `[use_x, 1]` avant rotation. `wall: true` exige un mur immédiatement derrière toute la largeur de la base. Marquer les murs dans la grille, y compris sur son pourtour. Écarter les parois incompatibles lors de la définition des secteurs.
- `rotations` autorise tout ou partie des quatre quarts de tour, dans le sens horaire. À 90°, le devant pointe donc vers la gauche. Le `yaw_deg` d’un objet secondaire ajoute une rotation locale autour de son pivot. Un `yaw_deg` positif de 90° transforme le vecteur `[x, y]` en `[-y, x]`.
- Sans `on`, un objet est posé au sol. Avec `on`, sa projection doit tenir intégralement sur le meuble au sol nommé dans le même groupe. Deux objets sur un même plan ne peuvent pas se chevaucher. Il y a un seul étage d’accessoires. Une étagère haute demande un ancrage explicite dans le moteur.

## Exploiter la proposition

Dans `grid` en sortie, `F` couvre l’emprise au sol. `groups` indique la recette, le pivot, la rotation et la case `use` de chaque poste. `placements` fournit pour chaque objet un identifiant local, son groupe, son type, son pivot, ses cases `cells`, son angle et le lien `on` vers le support éventuel. Dans le jeu, faire correspondre le centre de la case pivot et le point d’ancrage du modèle. Appliquer la convention d’angles du moteur, puis ajuster la hauteur sur le support réel. Contrôler la collision physique, l’animation d’ouverture, la caméra, les interactions et le passage avec le [gabarit du joueur](grille.md).

Conserver la graine entière `seed` et les données pour rejouer une solution. Changer la graine pour essayer une autre disposition à quantités équivalentes. `counts` donne les groupes obtenus. Un `shortfall` non nul signale un écart cumulé aux cibles de groupes, même si les bornes restent satisfaites. `options` compte les emplacements possibles avant conflits entre groupes et contrôle de circulation.

| Diagnostic | Action à essayer |
| --- | --- |
| `FURNITURE_ACCESS` | Réserver un passage continu entre les portes et tous les repères avant de placer le premier groupe. |
| `NO_FURNITURE` | Examiner les recettes sans emplacement, les conflits, les intervalles et les quotas. Tester un meuble plus étroit ou un autre mur. |
| `SEARCH_LIMIT` | La faisabilité reste inconnue. Garder la version existante, limiter les rotations, découper la pièce ou augmenter `max_states`. |

La recherche compte les listes d’effectifs explorées et les essais de placement, avec une limite de 25 000 par défaut et 100 000 au maximum. Elle n’exporte aucun groupe incomplet. Une pièce contient au plus 4 096 cases, 128 par côté, douze recettes, 64 groupes au plafond cumulé et 50 000 combinaisons de quantités. Les plans trop larges pour l’énumération des supports sont refusés. Pour plusieurs pièces, conserver les seuils et passages communs puis vérifier l’ensemble une fois chargé.
