# Du prototype au niveau chargé

Quand un niveau paraît minuscule malgré de bons chiffres, conserver les paramètres actuels du personnage. Mesurer d’abord le trajet le plus court, le premier lieu depuis lequel plusieurs objectifs sont accessibles et la portion du chemin déjà traversée. Pour chaque changement, noter l’option que gagne le joueur et le coût si elle échoue.

Depuis le dossier du skill, exécuter avec Python 3.9 ou ultérieur.

```sh
python scripts/review.py assets/review-production.json --html production.html
python scripts/export_plan.py assets/extensions.json proposition.json
python scripts/audit.py proposition.json
```

Le [manifeste](../assets/review-production.json) associe quatre contrôles sur les îlots et six études séparées. Les exemples sont fictifs. L’export crée un nouveau fichier et ne touche ni au projet ni à ses sauvegardes. Copier les entrées pertinentes dans le projet et indiquer `mode` égal à `project`. Chaque outil peut aussi se lancer seul avec `python scripts/NOM.py assets/NOM.json --json`.

| Choisir selon le problème | Ce que mesure le contrôle |
|---|---|
| [Agrandissement](extensions.md) · [extensions](../assets/extensions.json) | Insérer des séquences jouables en préservant les raccourcis et les cibles de durée. |
| [Espace parcouru](empreinte.md) · [footprint](../assets/footprint.json) | Distinguer terrain nouveau et retours dans les mêmes cellules en 2D et 3D. |
| [Scène chargée](scene.md) · [scene](../assets/scene.json) | Comparer repères, échelle, accessoires et populations actives à un instantané du moteur. |
| [Campagne](campagne.md) · [campaign](../assets/campaign.json) | Estimer la durée des branches compatibles et repérer les prérequis impossibles. |
| [Abris](abris.md) · [cover](../assets/cover.json) | Comparer le trajet le plus court et l’exposition continue entre deux abris. |
| [Patrouilles](patrouilles.md) · [patrols](../assets/patrols.json) | Mesurer le créneau de passage entre les rondes et la marge d’erreur. |
| [Chargement du monde](chargement.md) · [streaming](../assets/streaming.json) | Anticiper les cellules à charger à pleine vitesse et chiffrer le pic mémoire. |
| [Portes de course](portes.md) · [gates](../assets/gates.json) | Vérifier l’ordre des portes, le sens et les raccourcis sur un tour enregistré. |
| [Parcelles](parcelles.md) · [parcels](../assets/parcels.json) | Tester les empreintes des bâtiments, les accès et la place pour une extension. |
| [Tours de cartes](tours.md) · [cardturns](../assets/cardturns.json) | Distinguer les cartes abordables des actions légales et vérifier une suite de tours. |

## Mettre les chiffres en relation

1. Décrire le prototype puis les séquences candidates dans `extensions`. Sur les îlots, 12 combinaisons donnent trois plans compatibles avec les contraintes de durée et de distance. Le moins coûteux passe de 120 à 720 m. La voie directe reste chronométrée indépendamment.
2. Implémenter les décisions, lieux et conséquences sélectionnés dans la source que le moteur charge. Faire une traversée sans perdre de temps, une première visite et un essai d’échec. Garder les cinématiques, le retour après un échec et les temps de chargement dans leurs compteurs respectifs.
3. Enregistrer les positions sur le trajet et relever les repères dans la scène. L'exemple suppose que le personnage peut occuper les positions marquées. Pour un bouton sur un mur, utiliser la position d’interaction du joueur, sans la confondre avec le centre du modèle. Employer la même origine, les mêmes axes et les mêmes unités.
4. Si les quatre outils décrivent la même variante, ajouter `link` au cas de revue. `distance_tolerance` est la différence absolue admise entre la longueur du plan proposé et celle du tracé. `anchors` associe les noms de repères du plan et de la scène aux indices des sommets du trajet, à partir de zéro, dans l’ordre du parcours. `campaign_route` identifie la variante dont les secondes actives doivent correspondre à la découverte à 0,5 s près. Utiliser les noms distincts de passages non répétés.
5. `PATH_LENGTH`, `PATH_ANCHOR` ou `CHAPTER_TIME` signalent une incohérence. Vérifier d’abord la révision, le chemin, les unités et le profil. Ne jamais corriger les mesures pour faire coïncider une prévision périmée. Si les données portent sur des variantes différentes, les séparer.

Le raccord contrôle des totaux et des positions sélectionnées. Il ne valide ni la navigation entre deux échantillons, ni le ressenti. Pour les prérequis, sauvegardes et changements d’état, compléter avec les [traces](traces.md). Pour vérifier que le temps affiché correspond à de vraies parties, comparer les [essais](playtest.md).

## Décider ce qui mérite de changer

- Un grand détour sans choix se traite en donnant un avantage à une autre approche ou en raccourcissant le détour. Un retour peut être intéressant si la marée, les ennemis, un pouvoir ou l’enjeu changent.
- Si une porte est visible trop tôt, vérifier si le joueur peut réellement l’utiliser. Préserver une silhouette utile à l’orientation. Si toutes les commandes fonctionnent depuis l’entrée, changer les conditions d’usage et déplacer celles qui ne servent pas cette intention.
- Dans une zone imposée à l’échelle réelle, conserver la surface. Faire varier l’ordre, la coopération, les conséquences et la difficulté de lecture. Dans une partie de cartes, parler de tours, cibles et réactions. Dans une course, mesurer les trajectoires et le temps gagné.
- Une recherche limitée, un exemple synthétique et une mise en œuvre absente restent des inconnues. Lister les contrôles réellement passés, les mesures en jeu, les écarts et le prochain essai.
