# La porte protège-t-elle réellement l’objectif ?

Utiliser ce contrôle sur le sol praticable d’une salle ou d’un bloc de niveau lorsque plusieurs positions, chemins ou objets ouvrent la sortie. Tester la grille après implantation du mobilier. Une condition correcte sur le déclencheur de la porte peut laisser libre un passage voisin.

```sh
python scripts/lockroute.py assets/lockroute.json --json
```

## Reproduire trois défauts

La [serre](../assets/lockroute.json) est une petite séquence de test. Un fusible commande la séparation entre les salles, un badge ouvre un passage facultatif et la récolte valide le départ. Le trajet le plus rapide évite le badge. Il prend 28 pas de 350 ms et 3 500 ms d’interactions, soit 13,3 s au total. Le minimum de 11 s sert uniquement à cet exercice.

Modifier une copie du fichier à la fois et repartir de l’original entre les essais. Les coordonnées commencent à zéro.

| Altération | Résultat attendu | Décision à vérifier dans le jeu |
| --- | --- | --- |
| Remplacer le mur en `[8, 2]` par `.` | Sortie en 10,6 s sans fusible | Examiner la collision sur tout le seuil et la possibilité d’enjamber le mur. Si la brèche est voulue, revoir la condition de victoire et la durée de cette variante. |
| Retirer le verrou en `[17, 3]` | Sortie en 9,7 s sans récolte, trajet complet toujours possible en 13,3 s | Raccorder la validation de la récolte au déclencheur de sortie. Tester également l’approche par le haut. |
| Exiger `récolte` au lieu de `fusible` en `[8, 3]` | La récolte reste derrière le verrou qui l’exige | Replacer le prérequis avant la porte ou offrir un autre trajet cohérent vers lui. |

Un raccourci peut être intéressant. Déterminer si le jeu récompense une maîtrise, autorise une approche de rechange ou ignore une étape indispensable. Pour protéger une étape, corriger la règle de progression et le chemin physique, puis rejouer le témoin depuis la même sauvegarde.

## Exporter le parcours

- `grid` décrit un rectangle de chaînes. `#` et `F` bloquent le déplacement. `.`, `=` et `D` représentent du sol, un passage réservé et une porte. Une porte ne devient conditionnelle que si elle figure dans `locks`. Projeter au préalable le gabarit du personnage et ses dégagements sur le sol.
- `start` et `exit` sont des couples entiers `[x, y]`. La colonne croît vers la droite, la ligne vers le bas. L’inventaire est vide au départ. Le premier contact avec la sortie termine l’essai, même si des objectifs manquent. Un départ identique à la sortie prend zéro seconde. Un départ verrouillé ou une collecte sur la sortie invalide le modèle.
- `keys` associe chaque identifiant à une case `at` et une durée entière `use_ms`, éventuellement nulle. Le joueur choisit de prendre ou d’ignorer chaque pouvoir, activation ou objet. Plusieurs peuvent partager une case, y compris au départ. Chaque gain persiste et se prend au plus une fois.
- `locks` contient les cases `at` dont l’entrée exige **toutes** les prises de `needs`. Plusieurs conditions sur la même case se cumulent. Sur une porte large, inclure toutes les cases soumises au déclencheur.
- `required` indique les prises que le concepteur attend avant la sortie. Ce champ sert au contrôle et laisse les règles de la carte décider si le joueur peut les ignorer. Un objectif facultatif n’y figure pas.
- `step_ms` donne le temps entier strictement positif d’un pas cardinal. Le mesurer à la vitesse rapide soutenable pour ce secteur. `min_ms` fixe le plancher en millisecondes de la fin la plus rapide, y compris un contournement. Choisir 0 pour vérifier seulement la progression. Ne compter dans `use_ms` que le temps indispensable à la réalisation de l’action, sans attente artificielle.

## Lire les témoins

`fastest` donne la première fin possible, `compliant` la plus rapide avec tous les objectifs requis et `bypass` la plus rapide avec au moins un objectif manquant. Le rapport signale un `BYPASS` même si ce chemin prend plus longtemps que la solution complète. `ROUTE_SHORT` compare la durée minimale réelle du modèle à `min_ms`.

Chaque témoin contient les cases `path` du départ à la sortie, le nombre de pas `steps`, les temps `move_ms`, `use_ms` et `time_ms`, l’ordre des prises `order` et les objectifs omis `missing`. Les `actions` indiquent l’identifiant, la case, l’indice de pas dans le chemin et les instants `begin_ms` et `end_ms`. Une prise sur place n’ajoute pas de pas.

Si `EXIT_BLOCKED` apparaît, aucune fin n’a été trouvée après épuisement des possibilités. `REQUIRED_BLOCKED` signifie que seule une fin incomplète est possible. Dans ces deux cas, consulter `inaccessible_required` et `blocked_locks`. Ces derniers signalent les verrous dont au moins un prérequis demeure introuvable avant la sortie. Certains peuvent être des conséquences d’un premier blocage.

## Ce que le calcul garantit

La recherche en largeur depuis chaque repère s’arrête aux autres repères, puis l’algorithme de Dijkstra compare les temps cumulés sur les couples repère et inventaire. Aucun arc ne traverse une porte, une prise ou la sortie sans examiner sa case. Les déplacements sont bidirectionnels et les gains permanents. Les diagonales, sauts, changements de vitesse, dépenses de clés et portes qui se referment exigent un autre modèle. Pour les basculements, consulter les [changements de monde](basculements.md). Comparer les durées du modèle aux [sessions enregistrées](sessions.md) avant de modifier l’échelle.

Le calcul accepte 262 144 cases, 16 prises, 1 024 conditions et 64 positions distinctes de repères, départ et sortie inclus. `max_states` borne les couples découverts à un million par défaut et au maximum. La recherche s’arrête aussi au-delà de huit millions de transitions examinées. Avec `SEARCH_LIMIT` et `complete: false`, seuls les témoins déjà confirmés sont disponibles. Un résultat absent reste indéterminé. Réduire la zone et tester séparément les raccords avec les bons pouvoirs.
