# Mesurer l’encombrement à l’écran

```sh
python scripts/framing.py assets/framing.json --json
```

Comparer les vues [bureau et mobile](../assets/framing.json) à l’instant où le joueur doit agir. Répéter à la vitesse maximale, à la sortie d’un virage ou dans le pic d’un combat. Le rapport de [revue](revue.md) dessine les projections transmises.

## Exporter une vue

1. Donner à chaque vue `size: [largeur, hauteur]`, en pixels. Projeter les rectangles depuis la caméra active, interface comprise. L’origine est en haut à gauche. Garder les coordonnées hors écran dans `rect: [gauche, haut, droite, bas]`.
2. Ranger les `layers` du premier plan vers le fond. Employer un `id` stable par objet et une classe `kind` parmi `hud`, `actor`, `enemy`, `decor` ou `cue`. Les rectangles sont modélisés comme opaques. Un même objet conserve son identifiant sur tous les formats.
3. Dans `required`, fixer `min_visible_pct` et éventuellement `min_area_px` pour les signaux, adversaires ou commandes critiques. Un objet manquant déclenche `MISSING_CUE`. Un élément requis ne peut servir de décor ajustable.
4. Choisir `max_fill_pct` sur des vues de référence du jeu. Le calcul prend l’union des surfaces projetées à l’écran hors classe `cue`. Le recouvrement ne compte qu’une fois. `max_enemies` facultatif compte tout adversaire encore partiellement visible.

La visibilité d’un objet est sa surface restante après recadrage et retrait de l’union des masques précédents, divisée par sa surface initiale. Un repère à moitié hors écran peut donc échouer même sans obstacle devant lui.

Dans une copie, passer la limite basse du fanion mobile à 300 px. Il couvre le signal. `adjustable` associe aux décors déplaçables leur coût entier. Le test simule leur sortie du champ sur toutes les vues et recherche le moins de déplacements possible, puis le moindre coût. Il recompte les ennemis dévoilés. Le fanion seul suffit ici. La recherche est bornée à douze candidats et à un budget de calcul dépendant des vues.

Déplacer réellement le décor sur un autre support cohérent, reprendre les projections et contrôler le rendu. Cette approximation ignore les silhouettes complexes, transparences, contrastes et effets de mouvement. Vérifier la lisibilité dans le jeu avec le champ de vision, le zoom et la taille d’interface des joueurs.
