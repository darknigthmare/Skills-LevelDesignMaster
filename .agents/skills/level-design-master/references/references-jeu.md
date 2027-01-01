# Calibrer la durée sur des niveaux comparables

Pour identifier un mécanisme à essayer, voir le [corpus de jeux et de retours](corpus.md). Ses fiches ne contiennent pas de sessions chronométrées comparables. Constituer les relevés ci-dessous à partir de véritables parcours dont les conditions sont connues.

```sh
python scripts/benchmarks.py assets/benchmarks.json --json
```

Choisir de deux à cent niveaux différents du candidat, représentatifs de l’expérience souhaitée. Si tout le jeu est déjà trop court, partir du [dimensionnement](dimensionnement.md) et d’une tranche validée par l’équipe. Une moyenne interne peut reproduire le défaut du projet.

1. Décrire dans `context` la fonction de la mission, la difficulté, les possibilités de mouvement et le périphérique. Conserver la même description dans chaque groupe. Vérifier également l’équivalence pratique des versions `build`.
2. Choisir un `profile` et une `source` de participant uniques pour la comparaison. Garder `provenance` à `synthetic` pour les exemples. Consigner les `runs`, y compris les abandons, au format des [sessions](sessions.md). Garder le même protocole de chronométrage.
3. Fixer `min_wins` par niveau, `min_completion_pct` pour surveiller les abandons et les ratios acceptables avant la comparaison. Les seuils de la [démonstration](../assets/benchmarks.json) sont illustratifs.

Chaque référence contribue par la médiane de ses fins sur le parcours principal. La médiane de ces médianes pondère chaque niveau de manière identique. `spread_s` est la médiane des écarts absolus entre ces médianes et le centre. La fourchette vient des ratios choisis par l’équipe. Elle ne constitue pas un intervalle de confiance.

Dans l’exemple, les références de 360, 420 et 400 s donnent 400 s, avec une dispersion de 20 s. De 85 à 125 %, la cible va de 340 à 500 s. Le candidat à 382 s atteint 95,5 %. Le seuil optionnel `min_shortest_pct` compare sa meilleure fin à la médiane des meilleures fins des références. À 80 %, le plancher est 279,2 s. Rejouer tout raccourci avant de le déclarer problématique.

Une référence dont le taux de fin est trop faible ou un nombre insuffisant de fins dans un lot suspend la fourchette. Une chute du taux de fin du candidat reste signalée même avec une médiane comparable. Examiner les abandons, les temps de reprise et la lisibilité avant d’allonger. Si la médiane est trop basse, construire une séquence de jeu supplémentaire puis mesurer les nouveaux parcours.
