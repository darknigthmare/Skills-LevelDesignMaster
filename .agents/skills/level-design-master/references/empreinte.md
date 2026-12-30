# Détecter un parcours replié sur lui-même

```sh
python scripts/footprint.py assets/footprint.json --json
```

Le [tracé des îlots](../assets/footprint.json) couvre 720 m dans 12 cellules. Comparer au cas où le joueur parcourt plusieurs fois la même rue. Un aller-retour sur une rue de 360 m donne aussi 720 m, mais l’espace visité, les décisions possibles et les vues offertes sont différents.

## Mesurer le bon espace

- Donner `name`, `unit`, `origin` et `cell`. En 2D, utiliser deux coordonnées et deux tailles de cellules. En 3D, prendre trois axes et distinguer les étages. Choisir une cellule correspondant à une salle, un écran ou une unité paysagère, selon le projet. Justifier ce choix. Refaire une passe avec une autre taille ou une origine décalée de la moitié d’une cellule.
- `path` est une suite de 2 à 50 000 sommets dans les coordonnées du monde. Conserver les virages et les changements d’étage. Une ligne droite relie chaque paire de sommets. Séparer les téléportations, changements de carte et coupures de capture. Garder les chemins avec et sans détour dans des essais distincts.
- Donner dans `decisions` jusqu’à 1 500 positions nommées depuis lesquelles le joueur prend sa décision. Une commande verrouillée n’est accessible que dans certaines phases. Séparer les phases pour ne pas additionner des options incompatibles.
- `targets.min_cells` fixe le minimum de cellules traversées. `max_revisit_pct` borne la part de longueur parcourue dans des cellules quittées puis revisitées. `min_extent` peut imposer un éloignement minimal du départ à vol d’oiseau. `max_local` fixe le nombre de décisions tolérées dans `radius` autour de chaque décision, centre compris. Placer `max_local` à 1 dans l’exemple déclenche `LOCAL_CLUSTER` autour de l’échelle et de la tour.

## Ce qui compte comme retour

Chaque segment est découpé aux faces des cellules. La longueur de chaque morceau est affectée à une cellule, borne basse incluse et borne haute exclue. Les pauses ne comptent pas. Une inversion sans sortir de la cellule reste une visite continue. `busiest` classe les dix cellules aux passages les plus fréquents. La limite est de 200 000 morceaux de segments.

Une revisite ne prouve pas une répétition de gameplay. Pour un hub, une arène, un circuit ou un lieu 1:1, comparer des phases équivalentes. Vérifier ce que le joueur peut faire de nouveau au retour et tester ensuite les [lignes de vue](visibilite.md). Le dessin HTML suit les deux axes fournis et place le second vers le bas. Il ne montre pas les collisions et reste limité aux parcours 2D de 5 000 sommets ou moins.
