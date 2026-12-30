# De l’essai à la modification du niveau

Commencer avec le symptôme du joueur. Conserver une copie du jeu ou la révision, le départ, les options d’accessibilité, la graine et le trajet observé. Partir d’un seul contrôle et en ajouter un autre si la correction risque de déplacer le problème.

| Symptôme | Première mesure | Vérification après modification |
| --- | --- | --- |
| Tout se finit sans se déplacer | [Sessions](sessions.md) sur la route directe, puis en découverte | Rejouer le même enchaînement. Distinguer une action répétée, un choix et un nouveau résultat. |
| Le niveau ressemble à un tutoriel | [Durée de niveaux comparables](references-jeu.md) | Comparer médianes, fins rapides et abandons sur le même profil. |
| Les activités sont concentrées à l’entrée | [Espacement des objectifs](objectifs.md) sur le trajet normal et rapide | Préserver l’ordre, vérifier les nouveaux supports dans la scène et reprendre les temps. |
| Les décors cachent une menace ou un coût | [Cadrage](cadrage.md) au moment de la décision | Réessayer aux formats étroit et large avec l’interface et les effets. |
| Des passants ou convois se traversent | [Circulation](circulation.md) entre deux positions successives | Rejouer le décalage sur toutes les paires et au changement de vitesse. |
| Trop d’ennemis arrivent ensemble | [Renforts](vagues.md) par accès, rôle et durée de présence | Relever le pic local et global avec des survivants de la vague précédente. |
| Changer d’époque permet de sauter le défi | [Basculements](basculements.md) avec prérequis, appuis et retours | Rejouer le raccourci et vérifier qu’une arrivée valide ne devient pas une impasse. |
| Deux partenaires ne tiennent pas les postes à temps | [Coopération](cooperation.md) avec déplacements et latence | Tester les rôles inversés, le partenaire lent et le maintien commun. |
| Une commande est visible mais inutilisable assis | [Portée](porteegeste.md) sur le geste complet | Rejouer assis et debout en gardant la poignée accessible pendant tout le mouvement. |
| Une suite de touches semble impossible | [Cadence](cadence.md) avec maintien et relâchement | Vérifier les marges sur chaque périphérique, y compris les commandes remappées. |

## Exemple à reproduire

```sh
python scripts/sessions.py assets/sessions-short.json
python scripts/review.py assets/review-field.json --html revue-terrain.html
```

Dans la [station de pompage](../assets/sessions-short.json), trois pressions sur le même bouton suffisent en 1,6 s. L’audit signale `PLAY_SHORT`, `FEW_TARGETS` et `SAME_INPUT`. Ces seuils illustrent le contrat de ce puzzle. Le nombre d’actions ne mesure pas à lui seul la qualité.

Si cette commande constitue le secours prévu, préserver son accessibilité et suivre séparément les fins assistées. Si l’intention est de diagnostiquer une fuite, montrer deux conduites avec un indice de débit, faire choisir la conduite à isoler puis montrer l’effet sur le manomètre. En cas d’erreur, permettre de corriger la vanne. Rejouer avec la même visée fixe, puis avec un nouveau joueur. Ne pas imposer de temporisation pour atteindre la cible.

Le [second exemple](../assets/review-field.json) passe les dix contrôles avec des données fictives. Pour un vrai projet, préparer un [manifeste](revue.md) à côté des exports. Voici un cas avec des noms de fichiers à adapter.

```json
{
  "name": "Canal • essai après déplacement",
  "mode": "project",
  "cases": [{
    "id": "À pied • découverte",
    "plan": "canal/plan.json",
    "sessions": "canal/parties.json",
    "benchmarks": "canal/comparables.json",
    "min_discoveries": 3
  }]
}
```

Le `plan` permet de confronter les mesures au trajet prévu. Les `sessions` fournissent les durées des parties. Dans `benchmarks`, reprendre le tableau `runs` produit par `sessions.py --json` dans `candidate.runs` avec la même provenance et la même version. Omettre `benchmarks` sans références comparables. Fixer la taille du lot de test en fonction du projet.

## Adapter à la forme du jeu

Pour un jeu de cartes, instrumenter les décisions acceptées pendant un tour et compléter avec les [coups légaux](tours.md). Pour un builder, observer les ouvertures de parcelles et les convois. Pour une course, suivre les [portes](portes.md), les trajectoires des concurrents et la lecture du prochain freinage. Sur un monde ouvert, séparer les moyens de transport, les itinéraires et l’[espace réellement parcouru](empreinte.md). En 2D et 3D, mesurer les vues pendant l’action.

Rendre le résultat avec le chemin reproduit, la cause observée, la modification dans le jeu, les chiffres avant et après et ce qui reste à tester. Si le jeu n’a pas été modifié, indiquer clairement qu’il s’agit d’une proposition.
