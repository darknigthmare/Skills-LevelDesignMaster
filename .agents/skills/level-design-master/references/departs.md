# Vérifier chaque départ et chaque réapparition

Choisir une phase de manche, des profils de déplacement et un état de la carte. Vérifier les points que les joueurs peuvent réellement obtenir. Pour une réapparition en cours de manche, inclure parmi les adversaires les positions de contrôle déjà tenues au moment de la reprise. Refaire le relevé pour chaque changement de portes, d’équipement ou de disponibilité des ressources.

Depuis le dossier du skill, conserver `scripts/world.py` et `scripts/audit.py` à côté de `scripts/spawns.py`. Lancer avec Python 3.9 ou plus récent.

```sh
python scripts/spawns.py assets/spawns.json --json
```

Dans [le moulin](../assets/spawns.json), le profil léger atteint le pont en 5 s et le lourd en 5,5 s. Leurs soins les plus proches sont à 3 s. Chacun dispose de deux passages indépendants. La première menace déclarée touche le départ le plus exposé au bout de 8 s. Ces durées sont fictives.

## Construire le réseau dans le jeu

1. Mesurer chaque trajet à partir du premier contrôle effectif. Inclure les actions imposées sur la liaison, par exemple franchir un obstacle. Relever séparément le délai initial avant la prise de contrôle. Tester les deux sens et les gabarits en situation.
2. Marquer chaque point de passage partagé, même bref. Si les deux portes se rejoignent dans le même sas, représenter le sas par un seul nœud. Placer les issues au-delà de cet étranglement. Exclure les impasses du décompte des sorties.
3. Dresser la liste des postes depuis lesquels le départ peut être touché. Vérifier portée, obstacles, hauteur de caméra et état de l’abri avec [la visibilité](visibilite.md). Ajouter un poste intermédiaire si un adversaire peut tirer avant sa destination.
4. Mettre dans un même groupe uniquement des soins ou objectifs réellement interchangeables. Séparer chaque objectif obligatoire. Établir la tolérance d’écart d’après le temps nécessaire au premier arrivé pour verrouiller une ressource ou prendre un avantage décisif.

## Format de l’entrée

Toutes les durées sont des secondes positives ou nulles, au millième près. Les liaisons demandent des durées strictement positives. Les tables utilisent des noms de texte uniques.

| Champ | Mesure |
| --- | --- |
| `name`, `nodes` | Nom de l’essai et liste de lieux distincts. |
| `links` | Liste de liaisons `from` vers `to`. Ajouter `both: true` seulement si les deux sens ont les mêmes coûts. |
| `s` dans une liaison | Durée commune ou table de durées par profil joué. Dans cette table, l’absence d’un profil interdit la liaison pour ce profil. |
| `min_exits` | Nombre demandé d’issues indépendantes par départ, entre 1 et 16. |
| `min_safe_s` | Délai minimal après prise de contrôle avant le premier impact adverse possible. |
| `spawns` | Une entrée par départ testé, pour au moins deux équipes. Chaque entrée possède `node`, `team` et `profile`. Un même lieu peut être testé avec plusieurs profils sous des identifiants distincts. |
| `local` et `exits` par départ | Nœuds intermédiaires autorisés et nœuds de sortie. Ces deux listes et le lieu de départ sont disjoints. `local` peut être vide. |
| `fire_from` par départ | Liste des postes depuis lesquels un adversaire peut toucher ce départ. Une liste vide signifie qu’aucun poste n’a été déclaré. |
| Valeurs facultatives par départ | `ready_s` est l’instant de prise de contrôle depuis l’origine commune. `fire_s` est le délai avant impact après avoir atteint un poste de tir, quand ce joueur menace un rival. `protection_s` est la durée de protection après prise de contrôle. Valeurs par défaut de zéro. |
| `goals` | Pour chaque enjeu, donner `kind` parmi `objective` ou `resource`, une liste `sites`, une date limite `max_s` et un écart maximal `max_gap_s`. Ajouter `min_s` si un accès trop précoce pose problème. |

## Interpréter le résultat

- `spawns` conserve les chemins témoins. `arrivals` indique pour chaque enjeu le temps de déplacement `travel_s` et l’heure d’arrivée `at_s` incluant le décalage initial. La recherche suit les trajets autorisés du profil.
- `goals` indique les temps par équipe et profil, les départs manquants et l’écart entre les deux extrêmes atteignables. `complete` signale la couverture de tous les points. Un seul temps connu laisse `gap_s` inconnu. Même une moyenne identique entre équipes peut masquer un point injuste.
- `escapes` énumère jusqu’au quota demandé des chemins vers des sorties différentes, sans lieu partagé après le départ. Un flot à capacité unitaire par lieu permet de réaffecter un premier chemin pour en libérer un autre. Le contrôle porte sur l’indépendance. Vérifier aussi la durée des chemins obtenus et leur exposition réelle.
- `danger` indique l’adversaire le plus précoce et son itinéraire. `exposed_s` mesure le premier impact possible après la prise de contrôle si le tireur garde son poste. `vulnerable_s` tient compte de la protection. Une valeur `null` signifie qu’aucune menace n’a été trouvée dans les données fournies. Vérifier explicitement les angles absents et la prise de dégâts avant contrôle si le jeu l’autorise.

| Signal | Essai à refaire |
| --- | --- |
| `BOTTLENECK` | Condamner le passage le plus contesté et vérifier qu’un autre accès subsiste. |
| `NO_ACCESS` | Rejouer avec le gabarit concerné et vérifier les sens uniques. |
| `EARLY_ACCESS`, `LATE_ACCESS` | Rejouer l’itinéraire témoin depuis l’apparition, chrono commun démarré. |
| `START_GAP` | Comparer les deux extrêmes puis échanger les côtés et profils. |
| `EARLY_HIT` | Tirer depuis le poste indiqué, tester la fin de protection et déplacer l’abri si nécessaire. |

Le modèle suppose une carte figée, des liaisons indépendantes du chemin antérieur et des adversaires capables de tenir un poste. Vérifier en partie les réserves de sprint, les collisions entre joueurs, la consommation d’un objet par le premier arrivé et les restrictions de faction. Pour un mode asymétrique, choisir des critères adaptés aux rôles et étudier séparément les phases comparables. L’outil limite chaque étude à 128 départs, 64 enjeux et deux millions d’unités de calcul estimées. Une erreur de données ou de taille renvoie le code 2, les écarts le code 1 et les contrôles conformes le code 0.
