# Rejouer une revue complète

Utiliser cette revue pour comparer deux révisions d’un niveau, tester plusieurs scénarios ou conserver un rapport après correction. Pour un contrôle ponctuel, lancer directement l’outil concerné.

Le [manifeste des contrôles de parcours](../assets/review-routes.json) montre comment joindre les données de [mobilité](raccourcis.md) avec `shortcuts`, de [perception](pression.md) avec `pressure` et de [temps utile](engagement.md) avec `engagement`. Voir les [essais comparés](essais.md) pour passer des hypothèses aux relevés.

## Démarrer

Depuis le dossier du skill, conserver ensemble les fichiers de `scripts/` et lancer une des commandes suivantes avec Python 3.9 ou plus récent.

```sh
python scripts/review.py assets/review.json --html revue-demo.html
python scripts/review.py assets/review-failure.json --json
python scripts/review.py assets/review-estuary.json --html revue-estuaire.html
python scripts/review.py assets/review-routes.json --html revue-parcours.html
```

Le [premier manifeste](../assets/review.json) regroupe neuf études fictives. Son code attendu est 0, avec des réserves sur les essais humains. Le [second](../assets/review-failure.json) doit renvoyer 1. Il reproduit la compression du port, le blocage d’un chantier après un autre achat et les pénuries d’un itinéraire sans détour.

La [revue Estuaire](../assets/review-estuary.json) illustre `expedition`, `storeys`, `dressing`, `routines` et `crisis`. Associer `dressing` et `routines` dans un même cas vérifie que les personnages circulent bien sur le décor résolu. Pour `agentsim`, fournir le fichier de réglages seul avec `blockout` dans le même cas, ou un objet contenant `layout` et `config` pour un essai isolé. Le [directeur](directeur.md) permet ensuite de rejouer après correction.

Dans le projet, partir du plus petit manifeste utile. Remplacer les exemples par les exports de la scène, des règles et des sessions réelles. Un cas correspond à une version, une difficulté et un périmètre voués à rester comparables. Conserver les données de l’ancienne version avant les modifications. Ne pas additionner les temps d’itinéraires alternatifs ou de variantes d’une même mission.

```json
{
  "name": "Canal • révision 38",
  "mode": "project",
  "cases": [
    {
      "id": "Traversée à pied • normal",
      "plan": "r38/plan.json",
      "before": "r37/plan.json",
      "max_drop_pct": 12,
      "grid": "r38/quai.json",
      "population": "r38/placements.json",
      "encounters": "r38/renforts.json",
      "traces": "r38/transitions.json",
      "runs": {"file": "r38/parties.json", "source": "game", "build": "38"},
      "min_discoveries": 3
    },
    {"id": "Marché • ouverture difficile", "choices": "r38/marche.json"}
  ]
}
```

Dans cet exemple, la tolérance de 12 % et les trois découvertes sont des décisions d’équipe à adapter. Elles n’établissent aucun seuil universel. Le contrôle utilise les fichiers JSON locaux indiqués relativement au dossier du manifeste. Les sous-dossiers sont admis. Les chemins absolus, les sorties de ce dossier et les clés en double sont refusés. Aucun script du jeu n’est lancé. Garder les relevés anonymes et le rapport dans le projet.

Le [lot complémentaire](../assets/review-ten.json) se lance avec `python scripts/review.py assets/review-ten.json --html revue-dix.html`. Il vérifie dix situations indépendantes. Les deux premières utilisent le même port pour isoler rythme et reprises. Dans un projet, on peut associer les deux à un seul `plan` dans le même cas.

Si `match_route` figure dans `pacing` ou `checkpoints`, le cas doit fournir `plan`. Une route manquante ou un écart de plus de 1 ms entre les totaux déclenche `ROUTE_MISMATCH`. Comparer les temps actifs et, pour le rythme, les temps passifs. Cette vérification ne prouve pas l’identité de chaque jalon. Pour cela, utiliser les traces du moteur. Une restauration sans état mesuré apparaît dans les réserves.

## Choisir les contrôles

Le [lot de maquettes](../assets/review-layout.json) présente le plan assemblé, puis quatre exemples indépendants pour le mobilier, les gardes, les verrous et les détours. Dans un projet, `blockout` seul suffit pour assembler ses propres salles et tester les deux vitesses. Suivre le [guide de génération](maquette.md) pour produire la version jouable et les volumes 3D.

Le [lot des essais en jeu](../assets/review-field.json) réunit dix contrôles sur neuf cas. Voir le [guide des mesures](terrain.md) pour passer du premier signalement à une correction vérifiable.

Le [lot de production](../assets/review-production.json) associe agrandissement, tracé, instantané de scène et campagne. La clé facultative `link` vérifie leurs raccords. Voir la [méthode complète](production.md) et le format des liaisons. Les six autres scénarios sont indépendants.

`name`, `mode` et une liste non vide `cases` sont requis. Utiliser `example` pour les exercices et `project` pour les projets. Donner à chaque cas un `id` unique et au moins un contrôle indépendant. Omettre les autres clés.

| Clé | Source et périmètre |
| --- | --- |
| `blockout` | [Maquette complète](maquette.md) · Générer les pièces et leurs accès. Comparer les itinéraires normal, rapide, détourné et discret. |
| `furniture` | [Mobilier](mobilier.md) · Distribuer les ensembles et leurs accessoires avec un poste d’utilisation accessible. |
| `defenders` | [Postes de défense](defenseurs.md) · Répartir les rôles, les cônes de vision et la pression le long d’un passage. |
| `lockroute` | [Parcours verrouillé](chemin-verrouille.md) · Mesurer la fin la plus rapide avec pouvoirs, verrous et prises facultatives. |
| `detours` | [Détours des objectifs](detours.md) · Comparer le trajet direct au chemin optimal passant par tous les objectifs. |
| `sessions` | [Sessions](sessions.md) · Séparer le temps principal, les détours, les attentes et les reprises. Repérer une sortie obtenue par une commande répétée. |
| `benchmarks` | [Niveaux de référence](references-jeu.md) · Comparer la durée principale à celle de niveaux de même fonction, profil et difficulté. |
| `objectives` | [Répartition des objectifs](objectifs.md) · Choisir un minimum de déplacements d’objectifs compatible avec plusieurs trajets et vitesses. |
| `framing` | [Lisibilité à l’écran](cadrage.md) · Mesurer le masquage, les adversaires visibles et les décors à décaler sur toutes les vues. |
| `traffic` | [Circulation](circulation.md) · Repérer les collisions entre deux relevés de position et essayer un départ décalé. |
| `waves` | [Vagues de renforts](vagues.md) · Composer les vagues et distribuer les ennemis par entrée en tenant compte des survivants. |
| `shifts` | [Changements de monde](basculements.md) · Vérifier chaque basculement, ses conditions, le sol d’arrivée, les raccourcis et les retours. |
| `coop` | [Coopération](cooperation.md) · Attribuer les commandes par rôle et vérifier les maintiens simultanés. |
| `reach` | [Gestes et portée](porteegeste.md) · Vérifier les gestes debout et assis et chercher un emplacement compatible. |
| `rhythm` | [Cadence des commandes](cadence.md) · Tester les enchaînements, les maintiens et les marges par main et périphérique. |
| `extensions` | [Agrandissement](extensions.md) · Insérer des séquences jouables en préservant les raccourcis et les cibles de durée. |
| `footprint` | [Espace parcouru](empreinte.md) · Distinguer terrain nouveau et retours dans les mêmes cellules en 2D et 3D. |
| `scene` | [Scène chargée](scene.md) · Comparer repères, échelle, accessoires et populations actives à un instantané du moteur. |
| `campaign` | [Campagne](campagne.md) · Estimer la durée des branches compatibles et repérer les prérequis impossibles. |
| `cover` | [Abris](abris.md) · Comparer le trajet le plus court et l’exposition continue entre deux abris. |
| `patrols` | [Patrouilles](patrouilles.md) · Mesurer le créneau de passage entre les rondes et la marge d’erreur. |
| `streaming` | [Chargement du monde](chargement.md) · Anticiper les cellules à charger à pleine vitesse et chiffrer le pic mémoire. |
| `gates` | [Portes de course](portes.md) · Vérifier l’ordre des portes, le sens et les raccourcis sur un tour enregistré. |
| `parcels` | [Parcelles](parcelles.md) · Tester les empreintes des bâtiments, les accès et la place pour une extension. |
| `cardturns` | [Tours de cartes](tours.md) · Distinguer les cartes abordables des actions légales et vérifier une suite de tours. |
| `scope` | [Dimensionnement préalable](dimensionnement.md) par phases et vitesses. Avec `plan`, mêmes objectifs de temps et même unité. |
| `plan` | [Graphe du niveau](audit.md) avec découverte, fin rapide et exploration éventuelle. |
| `grid` | [Grille locale](grille.md) avec gabarit, mobilier, portes et sortie. |
| `population` | [Implantation](population.md) dans les volumes de la zone. |
| `sightlines` | [Visibilité](visibilite.md) depuis chaque poste et délai avant exposition. |
| `coverage` | [Couverture de la surface](couverture.md) en tenant compte des obstacles. |
| `world` | [Réseau du monde](monde.md), diversité, excursions et temps sans nouveau site. |
| `supplies` | [Approvisionnement](ressources.md), point de rupture et prises à prévoir avant un obstacle. |
| `encounters` | [Signaux, vagues et réponses](rencontres.md) pour une position de départ. |
| `racing` | [Circuit ou route ouverte](course.md) avec profil de vitesse. |
| `economy` | [Suite d’actions](economie.md) enregistrée ou proposée. |
| `choices` | [Choix possibles](choix.md) et réponses adverses sur un état initial. |
| `before` | Ancien graphe, avec `plan`. Garder unité et cibles identiques, y compris les bornes facultatives. |
| `pacing` | [Rythme](rythme.md) · Repérer les longues pauses entre décisions, les actions répétées et le retour trop rapide d’un pic de pression. |
| `checkpoints` | [Reprises](reprises.md) · Calculer où reprendre, combien de temps on rejoue et quels états ont changé au chargement. |
| `seeds` | [Génération](graines.md) · Comparer des graines rejouées à profil constant et retrouver celle qui bloque, se répète ou dépasse le budget. |
| `openings` | [Main de départ](ouvertures.md) · Comparer les chances de réunir une combinaison au tirage, après correction et après les pioches. |
| `jumps` | [Sauts](sauts.md) · Mesurer le temps laissé pour sauter en tenant compte des obstacles et de la réception. |
| `clearance` | [Déplacement 3D](gabarits.md) · Vérifier gabarit, paliers, postures et pente dans les deux sens. |
| `staging` | [Placement](implantation.md) · Répartir accessoires, PNJ et ennemis sur des supports compatibles en préservant les passages. |
| `spawns` | [Départs multijoueurs](departs.md) · Comparer les temps d’accès, les sorties indépendantes et la première menace pour chaque profil. |
| `extraction` | [Extraction](extraction.md) · Attribuer les places et vérifier le temps de maintien continu malgré les interruptions. |
| `logistics` | [Logistique](logistique.md) · Mesurer le premier lot, le débit et les retards de transport avant l’échéance. |
| `runs` | [Relevés de parties](playtest.md) avec `plan`. Indiquer `file`, `build` et `source`, soit `game` ou `synthetic`. |
| `traces` | [Événements de partie](traces.md) avec `plan`. Fournir la même version et la même provenance que `runs` si présent. |

Les contrôles utilisent leurs modèles respectifs. Une salle de la grille ne devient pas automatiquement un nœud du graphe. Documenter le secteur, l’état des portes, la caméra, le gabarit et les unités de chaque export. Faire un autre cas pour une deuxième rencontre ou une autre graine. Sur un monde ouvert, échantillonner aussi un départ en limite de cellule et un passage entre modes de transport.

## Lire les résultats

- `before` calcule les écarts actuels moins anciens en unités de trajet, secondes actives et secondes d’attente par route commune. Les codes apparus, récurrents et disparus comparent les **familles** de problèmes du graphe. Un code récurrent peut changer de lieu. Le verdict courant ignore les défauts de l’ancienne version.
- `max_drop_pct` entre 0 et 100 avec `before` alerte si la découverte ou le direct perd davantage que ce pourcentage, même si les deux durées passent les seuils habituels. La découverte utilise le temps hors répétitions identifiées. Une durée de référence nulle n’a pas de baisse calculable. Les écarts bruts restent disponibles. La disparition de l’exploration déclarée déclenche `LOST_ROUTE`.
- Avec `plan`, `sessions` alimente directement les relevés de parties. Si `runs` est aussi fourni, sa liste doit correspondre. Avec `benchmarks`, vérifier également les parties du candidat. Une version ou une provenance différente invalide le cas. Un écart d’identifiant, de profil, d’origine, de résultat ou de durée au-delà de 1 ms signale `SESSION_MISMATCH`. Le rapport suspend alors le décompte des découvertes.
- `min_discoveries` avec `plan` exige un nombre de tentatives terminées en découverte par de nouveaux joueurs. Seuls `mode=project`, `source=game` dans `runs` ou `sessions` et `source=new_player` sur chaque ligne peuvent compter. Sans seuil, le rapport mentionne l’absence d’essais. La provenance est déclarative et un identifiant unique de partie ne prouve pas l’identité du joueur.
- Si une partie et une trace portent le même identifiant, `RUN_MISMATCH` signale un désaccord sur la fin, le temps total, le hors-jeu, les reprises ou le temps conservé (principal plus facultatif), à 1 ms près. Le calcul demande une horloge et des catégories communes. Un temps inconnu reste inconnu. Les tentatives sans paire ne servent pas à ce rapprochement.
- `first_check` propose une manipulation prioritaire pour chaque cas en échec. Conserver le témoin ou la graine en échec. Corriger la cause dans le jeu, exporter la nouvelle version, relancer les mêmes cas et un cas voisin.

La sortie texte donne le bilan. `--json` conserve aussi les données par segment, les chemins et les témoins. `--html nouveau.html` écrit une page autonome avec tableaux, sections dépliables et tracé de la grille jusqu’à 80 × 80 cases. Choisir un nouveau nom à chaque export. Les deux options fonctionnent ensemble. La revue termine avec 0 pour les contrôles dans les bornes déclarées, 1 pour les écarts ou recherches incomplètes, 2 pour une erreur de données ou de fichier. Aucun de ces codes ne mesure le plaisir ou la qualité artistique.
