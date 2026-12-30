# Mesurer le détour imposé par les objectifs

Deux objectifs éloignés à vol d’oiseau peuvent se trouver sur le trajet direct. Comparer le coût de la sortie seule et celui de la sortie après toutes les prises. Une action utile sur le chemin peut suffire, en particulier lors d’un tutoriel ou d’une course contre la montre.

```sh
python scripts/detours.py assets/detours.json --json
```

Reprendre le [bassin](../assets/detours.json). La sortie seule demande 10 pas. Le passage par les deux commandes en exige 18. Déplacer `goals.alarme` à `[2,5]` ramène la longueur à 10. Le changement proposé vers `[7,1]` rend possible un passage de 18 pas sans réutiliser les mêmes cases.

1. Fournir `name`, `grid`, `start`, `exit` et un dictionnaire `goals` de 1 à 8 positions distinctes en coordonnées [x, y]. Les cases `#` et `F` bloquent. Les cases `. = D` sont praticables. L’arrivée termine le parcours. Les déplacements sont orthogonaux de centre à centre.
2. Dans `targets`, fixer `min_extra_steps`, `max_repeat_pct` et éventuellement `max_extra_steps`. Mesurer les retours sur des cases déjà visitées sur le trajet témoin. Un raccourci débloqué au retour peut donner du sens à une deuxième traversée.
3. Préparer `candidates` en associant aux identifiants déplaçables des listes de supports autorisés. Exclure les supports occupés et tenir compte du rôle de l’objet, des réserves, des ennemis et de l’accès au point d’usage.
4. Si le plan échoue, l’outil essaie chaque déplacement isolément. Il optimise à nouveau l’ordre de collecte puis préfère le moins de répétition et le moins de pas supplémentaires parmi les corrections admissibles. Une alerte subsiste tant que le plan courant échoue. Une recherche infructueuse ne dit rien sur une combinaison de plusieurs déplacements.

Conserver les objectifs qui obligent à prendre une décision, même avec peu de détour. Pour une génération procédurale, analyser les graines extrêmes et les reprises avec les pouvoirs du joueur. Vérifier dans le moteur la diagonale, les interactions à distance et les mouvements spéciaux. Utiliser le [solveur de verrous](chemin-verrouille.md) lorsque les prises prennent du temps ou ouvrent la navigation.
