# Ce qu’il reste à jouer avec toutes les mobilités

Prendre une mission dont la durée annoncée repose sur un itinéraire balisé. Relever les outils réellement disponibles au départ, les endroits où on les obtient, le coût de chaque transfert et les conditions du déclencheur de fin. [shortcuts.py](../scripts/shortcuts.py) travaille sur ces actions dirigées. Deux traversées des mêmes lieux peuvent employer des véhicules et des stocks différents.

```sh
python scripts/shortcuts.py assets/shortcuts.json
python scripts/shortcuts.py assets/shortcuts-failure.json --json
```

Le premier exemple retourne 0. Le second retourne volontairement 1. Une entrée mal formée retourne 2.

## Lire les deux chronomètres

Dans [Le lac de verre](../assets/shortcuts.json), on triangule un signal, puis on l’émet depuis une vigie. Le char à voile traverse le lac en 3D. Sur la paroi latérale, le jeu passe en 2D et le grappin consomme une charge. Ce sont des valeurs fictives à remplacer par des mesures du projet.

| Trajet | Jeu actif | Attente | Durée écoulée |
| --- | ---: | ---: | ---: |
| À pied par les dunes et le col | 415 s | 0 s | 415 s |
| Grappin, dynamo et survol | 249 s | 120 s | 369 s |
| Équiper le grappin, prendre le char et garder la charge pour le survol | 285 s | 0 s | 285 s |

Le temps actif baisse de 40 %, exactement la tolérance de cette démo. Le temps de recharge masque une partie de la réduction. Le meilleur joueur pressé a intérêt à conserver sa charge pour la fin. L’essai qui retire seulement la dynamo fait regagner 5 s actives car un autre transfert prend le relais. Retirer l’équipement du grappin en fait regagner 37. Ces effets se recouvrent, ils ne s’additionnent pas.

Dans [Mine des carillons](../assets/shortcuts-failure.json), un dash atteint le quai en 9 s sans sonner la cloche. La mission dure 150 s actives quand le signal est respecté. Vérifier le déclencheur final dans le moteur, puis essayer une sortie commune qui vérifie le signal ou un point de chute différent. Conserver un avantage au dash. Ne pas payer les secondes perdues en ajoutant un écran de chargement.

## Construire les données

- Déclarer `name`, `nodes` (2 à 256 lieux), `modes` (1 à 16), `start` avec `node` et `mode`, puis `exit` distinct. La sortie termine le parcours dès l’arrivée.
- Lister les faits permanents dans `flags` (jusqu’à 32), les acquis de cette sauvegarde dans `start.has`, les objectifs de conception dans `required`. Ces listes facultatives sont vides par défaut. Un objectif requis ne bloque pas la sortie de lui-même. Écrire les vrais contrôles dans `needs` pour faire apparaître les oublis.
- Pour une jauge partagée, indiquer `capacity` (0 à 64) et `start.charge` (0 à la capacité). Les deux valent zéro par défaut. Une charge initiale de 1 sans recharge modélise un usage unique.
- Décrire `actions` par identifiant unique (1 à 512). Chaque action porte `from`, `to`, `mode` exigé et `time_ms` actif. Une interaction sur place garde la même destination. Une acquisition facultative se modélise par une action distincte avec `grants`, et non par la simple visite du lieu.
- Ajouter si utile `needs` (tous les faits exigés), `grants` (faits acquis à l’arrivée), `switch` (mode après l’action), `wait_ms` (attente passive), `spend` ou `refill` (quantité positive, une opération à la fois). La recharge plafonne à la capacité. Aucun changement de mode, retour, déverrouillage ou plein implicite.
- Renseigner `announced` avec les identifiants des actions dans l’ordre prévu, répétitions comprises, jusqu’à 4 096 étapes. Utiliser des millisecondes entières non négatives. `min_ms` impose une durée active minimale et `max_saved_pct` le pourcentage entier maximal de jeu actif évitable, de 0 à 100. Les égalités passent. Fixer ces seuils selon la mission.
- Facultatif, `probes` contient au plus trois identifiants. Le solveur retire chacun séparément et recalcule le meilleur temps. Un retrait concerne une action, pas automatiquement tous les usages d’une capacité.

Pour comparer début de campagne et retour équipé, modifier `start.has` et le stock initial dans une copie, rejouer les deux fichiers et conserver les témoins. Sur une carte à téléporteurs, séparer l’activation d’une borne et le transfert qui l’exige. Ne déclarer un passage que si la portée, la collision, l’angle, le véhicule ou le point d’arrivée ont été testés dans la version visée.

## Exploiter le rapport

`audit(spec)` rejoue l’annonce et cherche les plus courts chemins sur les états (lieu, mode, faits, charge). À temps actif égal, le solveur préfère la plus faible attente. Pour le temps écoulé, il départage par temps actif. Les cycles de coût nul qui ne changent rien sont ignorés.

| Champ | Lecture |
| --- | --- |
| `announced` | Trajet prévu rejoué avec les mêmes contraintes |
| `fastest`, `compliant` | Minimum actif, puis minimum actif avec tous les objectifs |
| `quickest` | Minimum de temps écoulé avec les objectifs |
| `bypass` | Témoin sans tous les objectifs, même s’il est plus lent |
| `saved_ms`, `saved_pct` | Gain actif de `fastest` sur l’annonce. Pourcentage absent si la base est nulle |
| `added`, `skipped` | Actions inédites et lieux évités. Pour une attribution plus précise, voir `probes` |
| `searches` | Coût et état de chaque recherche. `states` et `transitions` du rapport cumulent ces passages |

Chaque trajet expose les lieux `path`, les identifiants `actions`, les faits manquants `missing`, puis `time_ms`, `wait_ms` et `elapsed_ms`. Les étapes `steps` indiquent le lieu, le mode, la charge et les nouveaux acquis après l’action, avec le temps actif et le temps écoulé cumulés. Une route non établie vaut `null`.

- `SHORTCUT_PLAN` signale une annonce impossible, incomplète ou sans tous les objectifs. La comparaison chiffrée est suspendue.
- `SHORTCUT_BLOCKED` indique l’absence de fin conforme après exploration complète. `SHORTCUT_BYPASS` fournit un parcours qui finit en omettant un objectif.
- `SHORTCUT_SHORT` et `SHORTCUT_DROP` comparent la sortie physique la plus rapide en temps actif aux deux seuils.
- `SHORTCUT_LIMIT` impose de découper la mission. Chaque recherche est bornée à `max_states` états (défaut et maximum 50 000), avec 500 000 transitions examinées au plus. Deux recherches principales et trois essais de retrait au maximum. Si `complete` vaut faux, une route non trouvée reste indéterminée.

Le modèle ne déduit aucun raccourci de la géométrie. Il ne simule ni recharge automatique en continu, ni plusieurs jauges indépendantes, ni durée aléatoire. Consigner séparément les temps observés en jeu, reproduire chaque témoin et vérifier que les rencontres restent pertinentes après le raccourci.
