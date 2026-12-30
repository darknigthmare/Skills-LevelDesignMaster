# Espacer des objectifs sur plusieurs routes

```sh
python scripts/objectives.py assets/objectives.json --json
```

Sur le [canal](../assets/objectives.json), la dérivation doit rester entre la mise sous tension et le déploiement. Dans une copie, déplacer `goals[1].current` de `écluse` à `console`. La commande se retrouve dans la même zone que la première, à 3 s sur le trajet direct et 12 s en découverte. La proposition la replace à l’écluse. Les intervalles entre les deux premières commandes reviennent à 48 et 91 s. Le balcon manque sur une route et le treuil coûte plus cher à déplacer.

## Construire les choix possibles

- Dans `routes`, indiquer par parcours `end_ms`, `min_gap_ms` et `max_gap_ms`. Inclure les intervalles du départ au premier objectif et du dernier à la sortie. Mesurer le temps de jeu principal sur chaque parcours.
- Relever les supports `sites` présents dans le jeu. Donner à chacun une `zone` et les instants cumulés `at_ms` par parcours. Omettre les parcours sur lesquels le support ne peut être atteint. Ne pas attribuer une heure fictive à un support inaccessible.
- Ordonner les `goals`, préciser `id`, `current` et `candidates`, une table de supports admissibles avec leur coût entier de déplacement. Vérifier les interactions, la portée, la fonction du lieu et le sens des indices en amont. Utiliser `fixed: true` pour bloquer un objectif.
- Par défaut, deux objectifs consécutifs doivent changer de zone. Utiliser `change_zone: false` pour une cabine, une arène, une table de cartes ou un puzzle local si ce choix est cohérent. Conserver des intervalles adaptés au jeu.

La recherche conserve le meilleur enchaînement par dernier support, en minimisant d’abord le nombre de déplacements, puis le coût cumulé des changements et enfin l’ordre lexical des supports. `max_moves` contrôle le budget après la recherche. Une proposition au-dessus du budget laisse une alerte. Si aucune solution n’existe, examiner l’étape bloquée et prévoir un autre support ou une nouvelle section jouable.

L’ordre reste imposé. Étudier séparément les variantes avec d’autres ordres et vérifier les [embranchements](choix.md). Après modification de la scène, reprendre les mesures. Un objectif déplacé peut changer la vitesse, le parcours et la visibilité des suivants.
