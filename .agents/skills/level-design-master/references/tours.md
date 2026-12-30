# Une carte abordable permet-elle vraiment d’agir ?

Prendre une main de départ concrète après les éventuelles corrections et fixer les pioches suivantes. Relever le mana, les cibles présentes et la règle du jeu à chaque tour. Vérifier si une même suite d’actions légales remplit tous les objectifs successifs.

```sh
python scripts/cardturns.py assets/cardturns.json --json
```

Le [duel fluvial](../assets/cardturns.json) reprend le paquet de trente cartes des [probabilités d’ouverture](../assets/openings.json), une main de cinq cartes et deux pioches. Avec un mana, l’éclaireur et l’outil sont abordables. Seul l’éclaireur est jouable, car l’outil demande un allié. Au deuxième tour, l’outil fournit une barque et la réponse neutralise une menace. Au troisième, les quatre points de mana permettent de jouer le renfort. La deuxième réponse en main n’a plus de cible.

## Reproduire une main sans action

Dans une copie du fichier, remplacer uniquement `hand` par cette main de même taille et relancer sur la copie.

```json
{"outil": 2, "réponse": 1, "renfort": 2}
```

Cette main respecte la correction économique du tirage. Au premier tour, aucun allié ne peut recevoir d’outil. Le résultat `NO_LEGAL_PLAY` donne le code 1. Examiner `first.blocked`, puis tester une main de remplacement ou une autre règle d’utilisation. Pour isoler un autre problème, reprendre la main initiale et réduire le mana du deuxième tour à deux. Les deux actions restent possibles séparément. Les jouer ensemble demanderait trois points. Le rapport signale `TURN_GOAL`.

## Décrire la partie

- Reprendre à l’identique la table `deck` de [l’ouverture](ouvertures.md). Chaque famille a un nombre entier d’exemplaires `count` et un coût entier en mana `cost`. Ici `hand` est la composition obtenue, sous forme de quantités positives par famille. Les pioches `draw` suivent ce format. Les quantités cumulées respectent le nombre d’exemplaires du paquet. Pour examiner plusieurs mains, préparer un cas par main.
- Nommer tous les compteurs persistants dans `initial`, y compris les ressources à zéro. Déclarer les plafonds éventuels dans `limits`. Séparer par exemple les cibles alliées et adverses, ou les cibles prêtes et épuisées. Donner des quantités entières positives ou nulles.
- Donner une règle par famille dans `rules`. Comme dans [l’économie](economie.md), les seuils `needs` et les dépenses `cost` sont vérifiés sur le stock avant paiement. Ici `rules.cost` est une table de ressources supplémentaires à consommer. Un besoin seul préserve la cible. Une dépense retire la cible ou le jeton d’usage. Ajouter `gain` après paiement et vérifier les plafonds. Une action refusée ne change rien. Chaque effet doit modifier au moins une ressource ou produire du mana.
- Une carte légale consomme un exemplaire en main et son coût en mana. `mana_gain` s’ajoute après paiement. `max_per_turn` limite les usages de cette famille pendant un même tour. Sans ce champ, les exemplaires disponibles et les ressources suffisent à limiter les usages.
- Décrire les tours dans `turns`. Au début de chaque tour, `mana` remplace le solde précédent et `draw` ajoute les exemplaires piochés. `set` impose les valeurs exactes de certains compteurs, par exemple la présence d’un attaquant adverse. Les autres persistent. Les cartes non jouées restent en main.
- À la fin du tour, vérifier ensemble les seuils de `goal` et le minimum de cartes jouées `min_plays`. Les deux sont facultatifs sauf au dernier tour qui exige au moins une condition. Le joueur peut passer dès que toutes les conditions du tour sont atteintes. La recherche envisage aussi des actions supplémentaires pour préparer la suite.

## Lire les preuves et les limites

`first` décrit la première décision. `affordable` filtre le seul coût de mana, `legal` vérifie toutes les contraintes et `blocked` détaille les refus. La recherche parcourt les suites légales tour par tour. Elle conserve chaque fin compatible avec les objectifs et regroupe les situations équivalentes. Chaque ligne de `turns` compte les états de départ distincts `starts`, ceux sans jeu immédiat `dead_starts` et les fins valides `ends`. Les familles `legal` sont disponibles dans au moins un départ. `playable` inclut les cartes débloquées en cours de tour. Ces ensembles peuvent réunir plusieurs branches incompatibles.

`solution` rejoue une branche complète avec les mains et ressources de départ et de fin. `plays` détaille le stock et le mana après chaque action. Quand toutes les branches échouent, `failure` illustre une suite sans action restante au premier tour impossible et `missing` précise ce qui lui manque. Cet exemple ne résume pas toutes les autres suites. Le code 0 confirme une possibilité dans ce scénario. Le code 1 signale un écart ou une recherche interrompue, le code 2 une entrée invalide.

Jusqu’à 24 familles, 500 cartes dans le paquet, 40 cartes vues au total, 24 compteurs et 12 tours. `max_states` vaut 10 000 par défaut, de 1 à 50 000. Sur `SEARCH_LIMIT`, `complete` vaut faux, les résumés couvrent seulement les tours entièrement explorés et `possible` reste inconnu sauf si une suite complète a déjà été observée.

Le modèle suppose une pioche connue et des effets déterministes, sans pile de réactions ni ciblage individuel implicite. Ne pas en déduire une fréquence de victoire. Utiliser [les probabilités](ouvertures.md) pour mesurer les tirages, puis [les choix adverses](choix.md) pour comparer les ripostes. Rejouer les variantes dans le moteur, notamment les refus de ciblage et la consommation effective des cartes.
