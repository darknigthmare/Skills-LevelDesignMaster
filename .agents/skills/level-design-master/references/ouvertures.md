# Une main de départ permet-elle d’agir ?

Définir l’intention du premier tour par faction et par position. Distinguer une carte abordable, la présence d’une unité et la combinaison permettant réellement d’interagir. Une faction réactive peut volontairement privilégier un outil. Vérifier ensuite que la réponse a une cible et que les ressources sont disponibles.

```sh
python scripts/openings.py assets/openings.json --json
```

Dans le [duel fluvial](../assets/openings.json), la règle de départ garantit une carte économique. Une présence sur le terrain arrive dans 76,70 % des ouvertures. La combinaison de réponse passe de 65,18 % au départ à 84,59 % après deux pioches. Monter son `min_pct` à 85 déclenche `DRAW`. Vérifier si le joueur dispose d’une réponse alternative avant d’augmenter les exemplaires.

## Décrire la règle réelle

- `deck` compte des familles disjointes par coût et rôle. Chaque carte physique appartient à une seule famille. Définir `count` et `cost` entiers. Conserver les cartes sans rapport avec le but dans le dénominateur. Une famille vide permet de comparer un même objectif entre factions.
- `hand` donne la taille du tirage initial et `draws` les pioches ultérieures sans remise. Refaire le calcul pour le second joueur si sa règle change. Aucun achat, défausse ou effet de carte n’intervient entre ces deux mesures.
- Chaque entrée de `goals` décrit des possibilités dans `any_of`. Les quantités d’une même possibilité sont toutes requises. Une seule possibilité suffit. Une main remplissant deux possibilités ne compte qu’une fois. `min_open_pct` vérifie le départ corrigé et `min_pct` l’état après les pioches.
- `policy.mode` vaut `none` par défaut. Avec `redraw`, si l’objectif nommé dans `keep` échoue, remettre toute la main dans le paquet, mélanger et tirer une seule nouvelle main. Avec `swap`, en l’absence de carte de coût inférieur ou égal à `max_cost`, échanger une carte du coût maximal de la main contre une carte admissible du paquet restant, si elle existe. Les exemplaires à égalité ont le même poids. Mélanger le reste après l’échange.

## Lire les résultats

`raw_pct` mesure le premier tirage, `opening_pct` le départ après la règle, `final_pct` la main augmentée. `exact` donne leurs trois fractions. `changed_pct` mesure la fréquence des échanges ou relances. Le calcul énumère les compositions de main selon les combinaisons sans remise et compare les seuils avant arrondi.

Regrouper les cartes équivalentes quand la limite de calcul est atteinte. Jusqu’à 500 cartes, 24 familles, 24 objectifs et 32 possibilités par objectif. La recherche s’interrompt à 500 000 opérations de génération comptées. Si le jeu autorise la relance partielle, un choix volontaire entre plusieurs remplacements ou un ordre de pioche déterministe, reproduire sa règle dans le moteur et relever les mains obtenues.

Pour chaque main à risque, reprendre le modèle de [choix et réponses](choix.md) avec les coûts, les cibles et le tour adverse. Tester une partie réelle sans la combinaison préférée. Ces probabilités ne mesurent ni le taux de victoire ni la qualité de l’équilibrage.
