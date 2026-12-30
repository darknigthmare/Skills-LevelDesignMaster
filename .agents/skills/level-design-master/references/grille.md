# Tester un trajet sur la grille de collision

Utiliser ce contrôle pour une carte 2D vue du dessus ou un étage 3D projeté au sol. Il répond à trois questions. Le personnage peut-il finir avec le gabarit prévu ? Peut-il terminer en oubliant une tâche obligatoire ? Un embranchement peut-il le coincer ?

Depuis la racine du skill, lancer avec Python 3.9 ou plus récent. Conserver `scripts/audit.py` à côté de `scripts/grid.py`.

```sh
python scripts/grid.py assets/grid.json
python scripts/grid.py mon-etage.json --json
```

Le [poste des pompes](../assets/grid.json) sert de petit test de circulation. Avec les portes ouvertes, la sortie est à 10 pas. Pour ouvrir A puis B, il faut passer par les deux commandes a et b. Le minimum réel du modèle est de 18 pas. Ces valeurs ne fixent aucune norme de longueur.

## Relever la carte jouable

1. Relever les collisions du niveau après placement du décor. Choisir le pas de grille selon la précision nécessaire aux portes et aux passages. Garder la taille d’une case, la version de la scène et l’origine du relevé avec le résultat.
2. Partir d’un champ de collisions brut. Si le moteur a déjà élargi les obstacles pour le rayon de navigation de l’agent, choisir `body` de 1 × 1 pour éviter une seconde marge. Sur une grille brute de 0,25 m, une empreinte de 0,70 × 0,45 m demande 3 × 2 cases par arrondi supérieur.
3. Relever les déclencheurs réels et les conditions du code de sortie. Dessiner à part les objectifs voulus par le concepteur. Recopier ces objectifs dans les conditions de sortie sans les vérifier dans le moteur masquerait un contournement.
4. Exécuter un contrôle par gabarit et par étage. Rejouer les trajets signalés dans la scène avec les collisions actives. Après correction, exporter de nouveau et comparer les mêmes mesures.

## Décrire le plan JSON

| Champ | Règle |
| --- | --- |
| `name` | Nom non vide de la scène et de la variante testée. |
| `rows` | Tableau de chaînes rectangulaire. Chaque caractère représente une case. Les coordonnées commencent à [0, 0] en haut à gauche, x vers la droite, y vers le bas. |
| `body` | [largeur, hauteur] en cases entières positives. Le coin supérieur gauche sert d’ancre. Toute l’empreinte doit passer, y compris au départ et à la sortie. |
| `objectives` | Liste des points à visiter pour un parcours complet. Utiliser [] pour un trajet libre. |
| `doors` | Une entrée par lettre de porte présente. Chaque liste contient tous les points requis pour ouvrir cette porte. Omettre ce champ en l’absence de porte. |
| `exit_needs` | Points que le jeu vérifie avant de terminer. Par défaut, la sortie est immédiatement active. |
| `min_steps` | Seuil facultatif en pas pour le trajet complet le plus court. Le déduire du projet et de l’échelle. |

Employer `.` pour le sol, `#` pour un obstacle fixe et `X` pour un objet bloquant amovible au moment de la conception. Les limites extérieures bloquent le déplacement. Une majuscule autre que S, E ou X représente une porte. Répéter cette lettre pour une porte de plusieurs cases. Une minuscule ASCII sauf v représente une clé, un interrupteur ou un objectif unique. Son activation est permanente. Les lettres des portes et des clés sont indépendantes.

Placer une seule ancre de départ `S` et une seule ancre de sortie `E`. Quand l’ancre atteint une minuscule, elle active ce point. On ne peut pas empiéter sur une porte fermée pour prendre la clé qui l’ouvre. Une sortie inactive reste traversable. Dès qu’elle est active, l’atteindre termine la partie. Les symboles `>`, `v`, `<` et `^` imposent le prochain déplacement de l’ancre vers la droite, le bas, la gauche ou le haut. Un mouvement forcé bloqué piège le personnage.

Exemple de sortie oubliée dans le code du jeu.

```json
{
  "name": "Atelier",
  "body": [1, 1],
  "rows": ["S..E", ".a.."],
  "objectives": ["a"]
}
```

Ici, on finit en 3 pas en ignorant la commande a. Le parcours complet en demande 5. Si la commande est indispensable, corriger la logique de sortie dans le jeu, vérifier cette condition en scène puis ajouter `"exit_needs": ["a"]` au relevé. La route de 3 pas doit disparaître.

## Lire les preuves et corriger

`audit(plan)` renvoie un dictionnaire avec `name`, `status`, `issues` (chaque entrée contient `code` et `detail`), `states`, `unreachable` et les trajets. La recherche en largeur mémorise la position et les points déjà activés. Les déplacements orthogonaux coûtent chacun un pas. Une recherche inverse depuis les sorties actives repère les états accessibles dont aucune fin n’est possible.

Chaque trajet vaut `null` s’il est impossible. Sinon, `steps` donne sa longueur, `path` ses coordonnées aux extrémités, virages et activations, et `collected` l’ordre des activations.

| Trajet | Interprétation |
| --- | --- |
| `optimistic` | Toutes les portes ouvertes, aucune interaction exigée. Les obstacles, le gabarit et les directions imposées restent actifs. |
| `fastest` | Fin active la plus proche selon les conditions du jeu. |
| `legal` | Fin active la plus proche avec tous les objectifs. |
| `bypass` | Fin active qui omet un objectif, même si ce détour est plus long que le trajet complet. |

| Signal | Action à vérifier en scène |
| --- | --- |
| `SPAWN_BLOCKED`, `EXIT_BLOCKED` | Dégager l’empreinte entière, vérifier la position de l’ancre et les bords. |
| `NO_EXIT`, `NO_LEGAL_ROUTE` | Dans le premier cas aucune fin ne fonctionne. Dans le second, seules des fins incomplètes sont possibles. Comparer à `optimistic` puis vérifier les dépendances des portes et sorties. |
| `UNREACHABLE` | Inspecter chaque point de `unreachable`, y compris un secret facultatif. Vérifier si une sortie active coupe son accès. |
| `BYPASS`, `SHORT` | Rejouer le contournement ou le trajet complet trop court. Vérifier la fonction des pièces et les choix disponibles avant d’ajouter de la distance. |
| `SOFTLOCK` | Rejouer l’état signalé. Offrir une voie de retour ou un autre moyen de finir. Ce contrôle cherche toute fin active, même incomplète. |
| `NARROW` | Le trajet `smaller_body` fonctionne avec une empreinte de 1 × 1. Examiner les angles et portes avec le gabarit réel. |
| `PROP_BLOCK` | Le trajet `without_props` fonctionne en retirant tous les X. Inspecter le mobilier sur toute la largeur de ce trajet. |

Les deux derniers essais ne se déclenchent qu’en l’absence de trajet complet. Chaque essai change une seule condition. Plusieurs causes simultanées peuvent donc rester à départager.

Le code de sortie 0 indique `within_model`, le code 1 indique `review` avec des points à examiner. Le code 2 indique une erreur de lecture, un format invalide ou un dépassement de capacité. L’API Python lève `ValueError` si la validation échoue. Limites de 150 000 cases, 150 000 états par recherche et 256 cases par empreinte. En cas de dépassement, découper par secteurs et vérifier séparément les conditions d’entrée et de sortie de chaque raccord.

## Portée de la mesure

Le nombre de pas multiplié par le côté d’une case donne une distance horizontale dans ce modèle. Mesurer la durée en jeu en tenant compte des actions, combats et hésitations. La grille ignore les diagonales, la rotation du gabarit, les sauts, la hauteur, les étages superposés, les clés consommables, les mécanismes réversibles, les obstacles mobiles et le coût variable des sols. Valider ces comportements avec le contrôleur du jeu. Un trajet trouvé sur une projection ne garantit pas sa faisabilité dans le moteur.
