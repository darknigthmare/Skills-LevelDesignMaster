# Comparer les trajets d’abri en abri

Pour une scène de jeu en vue subjective ou à la troisième personne, vérifier le temps continu pendant lequel un adversaire fictif peut toucher le personnage entre deux abris. Même avec deux extrémités protégées, le passage intermédiaire peut exposer le joueur trop longtemps. Fixer la limite de durée d’après les règles de dégâts du jeu et les essais avec le public visé.

Depuis le dossier du skill, lancer avec Python 3.9 ou plus récent.

```sh
python scripts/cover.py assets/cover.json --json
```

## Rejouer la verrerie des méduses

Dans [la galerie des prismes](../assets/cover.json), deux méduses flottent face à une allée bordée de bacs. La posture debout laisse le personnage visible au-dessus des bacs. S’accroupir puis se relever demande deux transitions de 300 ms.

| Trajet | Durée | Plus longue exposition | Exposition cumulée |
| --- | ---: | ---: | ---: |
| Direct, debout | 2 800 ms | 2 800 ms | 2 800 ms |
| Par les deux bacs, accroupi | 4 600 ms | 550 ms | 1 500 ms |

Avec un pas de 25 ms, la traversée entre les deux bacs atteint un pic de 550 ms. Les postes `prismes` et `lentilles` sont pourtant tous deux protégés. À l’arrivée, les 175 ms à découvert avant le redressement s’ajoutent aux 300 ms de transition.

**Variante négative.** Dans une copie de l’exemple, réduire `max_travel_ms` de `4700` à `4500`. Le détour dépasse désormais le délai. `LONG_EXPOSURE` signale que le meilleur trajet restant expose le joueur pendant 2 800 ms pour 650 ms admises. Tester une nouvelle position du second bac ou recaler le délai d’ouverture de l’ascenseur, puis chronométrer de nouveau les trajets concernés.

## Décrire la scène

| Champ | Donnée attendue |
| --- | --- |
| `name`, `unit`, `dimensions` | Nom de l’essai, unité de distance et nombre d’axes, 2 ou 3. Garder les mêmes axes partout. Dans l’exemple, Y représente la hauteur. |
| `start`, `exit` | Identifiants distincts des postes de départ et d’arrivée. |
| `nodes` | Table de postes avec `stance` pour la posture et `at` pour le point du corps à tester. Déclarer des postes séparés quand la posture change. |
| `links` | Trajets rectilignes orientés `from` vers `to`, avec le temps mesuré `ms`. Décomposer les virages, les changements de vitesse et les animations. Déclarer le sens retour séparément s’il est possible. |
| `threats` | Adversaires fictifs fixes avec `at`, direction `facing`, angle total `fov_deg` et portée `range`. Même géométrie que pour [les lignes de vue](visibilite.md). |
| `blocks` | Table d’obstacles solides. Chaque `box` contient les deux coins minimal et maximal, faces incluses. Une boîte masque le personnage et interdit les déplacements qui la touchent. |
| `sample_ms` | Pas maximal entre deux bornes de mesure. Chaque tranche inclut aussi un test au milieu. |
| `max_travel_ms`, `max_exposed_ms` | Durée maximale du trajet et pic d’exposition continue admissible. L’égalité est acceptée. |

Les temps sont des entiers en millisecondes. Les trajets, le pas et le délai total doivent être strictement positifs. Le nom de la posture sert à lire le rapport. **Les coordonnées du point testé déterminent son exposition.** En vue de dessus, une hauteur d’abri variable exige une scène 3D ou des relevés séparés.

## Interpréter le rapport

- `points` liste les adversaires qui peuvent toucher chaque poste. `blocked_links` recense les trajets écartés à cause d’obstacles. `NO_COVER_ROUTE` indique que le réseau praticable ne relie plus les deux extrémités.
- `fastest` donne un trajet de durée minimale. Si celui-ci dépasse la limite, `COVER_TIME` apparaît et `route` reste `null`.
- `route` minimise le plus long intervalle continu d’exposition sous la contrainte de temps. À pic égal, il privilégie la durée de trajet la plus courte. Le calcul conserve plusieurs arrivées possibles à une même jonction, car une entrée encore exposée peut rendre la suite plus difficile.
- Dans `segments`, `prefix_ms` et `suffix_ms` mesurent les durées exposées au début et à la fin de chaque liaison. `carry_ms` cumule l’exposition continue en cours à l’arrivée en tenant compte des liaisons précédentes. Changer d’adversaire ou franchir un poste sans répit ne remet pas le compteur à zéro. Une tranche comptant plusieurs adversaires ne contribue qu’une fois au cumul `exposed_ms`.

Chaque tranche est classée exposée si au moins une des trois sondes donne une ligne d’action libre. Une tranche entièrement protégée selon ces sondes interrompt la série. Ce calcul peut élargir une exposition ou manquer un intervalle plus court que le pas. Réduire le pas et comparer les résultats, puis vérifier dans le moteur les passages étroits, la caméra, les points sensibles du corps et les collisions du [gabarit](gabarits.md). Rejouer avec les abris détruits ou un autre état des adversaires. La recherche suppose un état fixe, des liaisons répétables et un mouvement uniforme par liaison.

Le modèle accepte jusqu’à 256 postes, 32 adversaires, 256 obstacles et 1 024 liaisons. Il limite les sondes à 120 000, leur coût estimé à deux millions d’opérations et la recherche à un million de comparaisons estimées. Le code 0 valide les critères du modèle, le code 1 indique un écart et le code 2 refuse une entrée invalide ou trop grande.
