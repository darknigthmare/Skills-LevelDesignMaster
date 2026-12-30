# Passer du plan aux volumes jouables

Utiliser la grille pour un secteur composé de salles ou de parcelles raccordables sur un même sol, en vue de dessus ou pour préparer des volumes 3D. Pour les sauts latéraux, les circuits et les parties sans trajet, conserver les mesures propres au [genre](genres.md). La largeur d’une case doit permettre au personnage et à sa collision de passer.

1. Relever l’échelle, la taille du joueur et ses vitesses normale et rapide tenables. Reprendre la [fiche de niveau](../assets/brief.md). Pour une mission entière, construire plusieurs secteurs reliés et comparer les [branches de campagne](campagne.md).
2. Conserver les lieux et conditions de victoire réels. Affecter une fonction à chaque salle et une conséquence à chaque commande. Indiquer les passages alternatifs promis au joueur. Réserver les parties calmes et les points de vue.
3. Adapter une copie du [plan du port](../assets/blockout.json). Remplacer les valeurs et les instructions affichées. Pour une carte existante irrégulière, importer sa grille dans [lockroute](chemin-verrouille.md) ou le [test des détours](detours.md).
4. Exécuter le contrôle et essayer la carte. Conserver la version initiale pour comparer les trajets.

```sh
python scripts/blockout.py assets/blockout.json --json
python scripts/export_blockout.py assets/blockout.json essai-01
python scripts/review.py assets/review-layout.json --html rapport-01.html
```

## Décrire les pièces

| Champ | Décision |
| --- | --- |
| `name`, `size`, `cell_m` | Nom, largeur et hauteur d’une pièce en cases impaires de 9 à 41, mètres par case. X augmente à droite et Y descend dans le plan. |
| `rooms` | Dictionnaire de 2 à 32 pièces. Chaque `pos` est une position entière sur la grille de pièces. `label` et `purpose` indiquent le lieu et l’action à faire. |
| `shape` | `hall` pour une salle ouverte, `pillars` pour quatre piliers, `cut` pour des angles coupés, `cross` pour des bras resserrés, `bays` pour des renfoncements latéraux. |
| `links` | Chaque paire `a`, `b` ouvre les murs communs de salles voisines. `needs` exige les clés indiquées dans les deux sens. `alternative: true` coupe ensuite ce passage pour tester une deuxième voie. |
| `start`, `exit` | Identifiants des salles. Le départ et l’arrivée sont au centre. La première entrée sur la case de sortie termine la partie. |
| `goals` | Jusqu’à 12 commandes nommées. Chacune a une `room`, une position locale `at` sur le sol et une durée active `use_ms`. Son acquisition est permanente. |
| `required` | Commandes indispensables. Seuls les verrous intégrés dans `links` imposent l’action. Le solveur signale toute sortie qui évite un objectif requis. |

Limites de 65 000 cases, de 0 à 15 par axe pour les coordonnées des pièces et de huit essais de fermeture. Un mur occupe les limites de chaque pièce. Les ouvertures se touchent par deux. La maquette couvre un seul étage.

## Peupler sans bloquer

Dans `styles`, définir des [recettes de mobilier](mobilier.md) selon l’usage du lieu. Associer chaque pièce par `style`. Distinguer l’établi, l’étau posé dessus et la caisse de pièces au sol. Donner à chaque poste un espace de manipulation. `seed` permet de reproduire une implantation.

Le générateur réserve les liaisons entre portes, commandes et centre. Il préserve ensuite les postes d’usage pour éviter d’y placer un garde. Vérifier dans le moteur les portes battantes, la hauteur et l’animation d’utilisation. L’export global mesure les angles depuis la droite avec 90° vers le bas. Il convertit la convention propre au mobilier.

Dans `squads`, reprendre un [dispositif de défense](defenseurs.md). `watch` associe `squad` à une traversée entre deux voisins `from` et `to` en passant par le centre. Le placement tient compte des obstacles, de la première alerte et de la pression sur cette traversée. Les cônes sont recalculés sur les cases de la pièce, les autres postes étant opaques. Le modèle exclut les déplacements des gardes, les tirs et le bruit entre salles.

## Évaluer la durée

Calculer les deux durées par case avec `1000 × cell_m / vitesse_en_mètres_par_seconde`, arrondies à la milliseconde. Dans `targets`, fixer `step_ms`, `rush_step_ms`, `min_ms` et `rush_min_ms`. Le second test divise les durées de commande par deux avec arrondi inférieur. Les deux recherches optimisent indépendamment l’ordre des prises et les déplacements.

`min_steps` fixe une longueur minimale sur le trajet normal optimal. `max_ms` prévient les parcours obligatoires excessifs. `max_repeat_pct` limite les arrivées sur des cases déjà visitées sur le trajet témoin. Aucun forfait de combat ou d’attente ne s’ajoute. Si la durée manque, `missing_steps` donne l’équivalent en déplacement à paramètres constants. Construire une nouvelle décision ou revoir l’implantation puis mesurer à nouveau.

Activer `stealth: true` si le jeu promet une infiltration complète. Ce test retire les postes et les cases surveillées puis recherche une sortie avec les commandes requises. Chaque pas surveillé compte une fois même sous plusieurs regards. Des trajets de même longueur peuvent avoir des expositions différentes. Les gardes restent franchissables sur la voie normale.

## Exemple et contre-épreuves

Le port représente une courte séquence. Une case vaut 1,25 m et le pas normal 0,5 s. Les trois commandes coûtent ensemble 13 s.

| Test | Pas | Durée estimée | Observation |
| --- | ---: | ---: | --- |
| Normal | 206 | 116 s | 257,5 m et 14 pas exposés sur ce tracé |
| Rapide | 206 | 68,3 s | 0,3 s par pas et actions réduites |
| À couvert | 214 | 120 s | Aucun pas dans le champ de vision |
| Liaison triage / estacade fermée | 232 | 129 s | Le quai reste disponible |

- Retirer `needs` à la liaison vannes / sas pour détecter `BYPASS`. Réparer le déclencheur et contrôler la sortie en sens inverse.
- Fixer `min_steps` à 240 pour reproduire `LAYOUT_SMALL`. À contenu inchangé, 34 pas manquent au trajet normal. Étudier un nouvel espace avec une vraie fonction.
- Passer le budget de l’escouade à 4 pour provoquer `NO_DEFENSE`. L’effectif minimal coûte 5. Revoir les rôles et les points d’arrivée.
- Pour reproduire une infiltration impossible, revenir à la graine 43 avec une portée de 5 cases et une ouverture de 90° pour le guetteur, puis 80° pour le garde. Comparer les angles depuis chaque accès.

## Reprendre dans le jeu

L’export utilise un dossier neuf seulement si les contrôles aboutissent sans alerte. Le code 1 indique un écart et le code 2 une erreur de données ou de fichier. Une interruption d’écriture peut laisser un dossier partiel. La [revue](revue.md) reste utilisable pour examiner un cas en échec.

- `play.html` fonctionne localement. Suivre un tracé ou le masquer, cliquer sur une destination, avancer aux flèches ou en ZQSD, valider avec E. Rejouer une voie, la mettre en pause et reprendre la main.
- `layout.json` conserve les cases, portes, commandes, positions, rotations, usages, itinéraires et résultats. `map.svg` affiche le plan.
- `geometry.json` contient les boîtes, marqueurs et verrous en mètres. `scene.obj` importe les volumes statiques. Voir les [conventions 3D](geometrie.md).

Replacer les volumes dans les axes du moteur. Lier chaque commande à une action disponible et chaque porte aux bonnes conditions. Remplacer les boîtes par les modèles du projet. Contrôler le chargement avec [la capture de scène](scene.md), puis mesurer les [sessions](sessions.md). Essayer chaque voie et tenter de sauter chaque étape. Distinguer mesures du modèle et observations de joueurs.
