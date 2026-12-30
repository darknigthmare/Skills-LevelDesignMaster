# Exporter et vérifier les volumes de jeu

## Créer directement une scène Blender

Après [la génération du niveau](maquette.md), avec Blender 5 disponible, appeler le [convertisseur](../scripts/blender_layout.py) dans un nouveau processus en arrière-plan. Depuis le dossier du skill, pour l’exemple exporté dans `essai-01`, utiliser la commande suivante.

```sh
blender --background --factory-startup --python-exit-code 1 --python scripts/blender_layout.py -- essai-01 essai-01.blend
```

Le convertisseur vérifie pour chaque boîte la correspondance du centre et des dimensions après passage en coordonnées monde Blender, dans la limite de 1 mm. Sa convention convertit (X,Y,Z) en (X,−Z,Y). Une erreur d’échelle, des volumes incompatibles ou un fichier de destination déjà présent arrêtent la conversion.

Dans Blender, masquer ou afficher les collections par rôle. Les postes, commandes et verrous ont leurs propres marqueurs. Les propriétés personnalisées des meubles conservent le groupe, le support et le cap dans le plan. La caméra présente une vue d’ensemble. Les marqueurs servent à l’intégration des règles dans le moteur. Pour reproduire précisément la traversée, utiliser la grille et les itinéraires dans `layout.json`.

## Générer par programme

Conserver le résultat du générateur, y compris la grille résolue et ses placements. Le [module de géométrie](../scripts/geometry.py) en déduit un plan vectoriel, une liste de boîtes et de marqueurs en mètres et une maquette statique pour les outils qui importent le format Wavefront OBJ.

Avec le dossier `scripts` accessible à Python, utiliser le résultat `r` de la génération dans le code suivant. Choisir des noms disponibles pour ne pas remplacer un export existant.

```python
import json
from pathlib import Path
import geometry

scene = geometry.build(r)
for name, text in (
    ("plan.svg", geometry.svg(r)),
    ("scene.json", json.dumps(scene, ensure_ascii=False, indent=2, allow_nan=False)),
    ("volumes.obj", geometry.obj(scene)),
):
    with Path(name).open("x", encoding="utf-8") as stream:
        stream.write(text)
```

## Lire le plan

Le vert marque le départ et le drapeau blanc indique la sortie. Le trait turquoise reproduit le chemin `fastest.path`, y compris un éventuel contournement. Les disques jaunes numérotent les objectifs selon l’ordre du dictionnaire `keys`. Les cadenas indiquent les cases conditionnelles. Les flèches rouges montrent l’orientation des adversaires. Le mobilier est terre cuite et les accessoires sont clairs. Survoler un marqueur pour lire son identifiant. Quand plusieurs objets partagent une case, vérifier aussi les listes de l’export.

Contrôler le [parcours verrouillé](chemin-verrouille.md) avant de retenir le tracé. Une route qui repasse par le même couloir se recouvre sur le plan. Comparer ses pas, ses prises et ses durées avec les données du jeu.

## Passer de la grille à la scène

- L’origine de la grille se trouve dans le coin supérieur gauche. Le sol est à Y = 0. X augmente vers la droite et Z vers le bas du plan. Le centre de la case `[x, y]` vaut `[(x + 0.5) × cell_m, 0, (y + 0.5) × cell_m]`. Conserver une unité de scène par mètre. Avec un autre axe vertical, convertir ensemble les volumes et les repères.
- `volumes` contient `id`, `kind`, `center` et `size`. Les trois dimensions sont les longueurs complètes des arêtes, dans l’ordre X, Y, Z. Le sol couvre les cases praticables et le dessous du [mobilier](mobilier.md). Les murs sont limités à la première épaisseur de cases `#` autour du sol, coins compris. Les plages horizontales identiques sont fusionnées verticalement. Chaque meuble conserve ses propres volumes.
- Les hauteurs servent à la prévisualisation. Le sol a 12 cm d’épaisseur sous le niveau zéro. Les murs mesurent 3 m, les meubles 90 cm et les accessoires 20 cm. Les objets sur support reposent à 90 cm. Remplacer ces hypothèses par les dimensions réelles avant les essais de visibilité, de portée et de collision.
- `props` associe les identifiants des meubles aux volumes et conserve `group`, `on`, `at`, `cells` et `yaw_deg`. La position est celle du point d’ancrage de la recette. Les boîtes englobent des cellules **déjà tournées**. Appliquer l’angle à la ressource finale selon son pivot, sans tourner de nouveau les boîtes. Les cases `F` sans fiche d’objet restent matérialisées.
- `markers` rassemble départ, sortie, objectifs et adversaires. Chaque fiche associe `at` à `position`. Le cap d’un adversaire est de 0° vers +X et de 90° vers +Z. `locks` cumule les prérequis sur une même case et reste séparé des volumes. Recréer les déclencheurs et les obstacles conditionnels dans le moteur du projet.

## Vérifier l’import

Importer le fichier OBJ avec Y vertical et une échelle de 1. Les noms des objets correspondent aux identifiants des volumes. Chaque boîte possède huit sommets et six faces quadrangulaires orientées vers l’extérieur. Pour contrôler l’échelle, comparer une largeur connue de dix cases à `10 × cell_m`. Vérifier le côté du départ, la sortie et une orientation d’adversaire avant de remplacer les volumes par les modèles.

L’OBJ représente uniquement les volumes statiques du sol, des murs et du mobilier. Il ne contient ni scripts, ni navigation, ni matériaux, ni portes dynamiques, ni acteurs. Les marqueurs et règles restent dans les données JSON. Valider en jeu le passage avec le gabarit, la caméra et les vitesses du projet, puis reprendre les temps sur les itinéraires principaux.
