# Distribution des activités en monde ouvert

Auditer un réseau de déplacements en 2D ou 3D. Vérifier ce qu’un joueur peut atteindre, ce qu’il rencontre sur sa trajectoire et ce qui lui permet de repartir. Même à l’échelle 1:1, deux lieux sur des rives opposées peuvent être proches à l’écran et séparés par un long détour.

Depuis le répertoire du skill, avec Python 3.9 ou ultérieur, essayer le [delta des vergers](../assets/world.json).

```sh
python scripts/world.py assets/world.json --json
```

## Préparer une carte exploitable

1. Choisir un état de progression et un mode de déplacement. Mesurer les temps porte à porte dans le jeu, avec relief, collisions et franchissements. Garder la géométrie à son échelle. Refaire le plan à pied, en véhicule, avant et après l’ouverture des raccourcis si ces variantes existent.
2. Marquer chaque bifurcation réellement praticable, départ, abri et site jouable. Couper un lien à chaque embranchement. Deux routes superposées sans accès ne partagent aucun nœud. Modéliser une chute ou un courant en sens unique. Décomposer les passages parallèles par des points intermédiaires distincts.
3. Affecter à chaque site sa principale activité jouable, par exemple enquête, course ou récolte. Regrouper les marqueurs d’une même interaction. Une grappe de pickups n’est pas à elle seule une série d’activités indépendantes. Ne compter un refuge que si le joueur peut réellement y obtenir le répit promis.
4. Définir les budgets d’après les traversées testées. Un bourg peut offrir plusieurs choix immédiats. Un marais contemplatif peut autoriser de longues plages calmes avec un repli accessible. Vérifier chaque rôle depuis ses entrées et sur la durée du trajet.

## Contrat JSON

Le plan porte un `name`. Les identifiants sont des textes non vides. Les temps utilisent les secondes, au millième près, avec des seuils inclusifs. Toutes les valeurs sont positives ou nulles. Les nombres de sites, de catégories et de sorties sont entiers.

| Table | Contenu |
|---|---|
| `roles` | Pour chaque rôle, fixer le temps d’accès `reach_s`, les nombres `min_sites` et `max_sites` et la diversité `min_kinds`. Ajouter `refuge_s` pour imposer un temps maximal de repli. |
| `nodes` | Pour chaque lieu, donner sa `zone` géographique et son `role`. Facultativement, préciser la catégorie `activity` et le booléen `refuge`. Une jonction simple n’a pas d’activité. |
| `links` | Liste de liaisons avec `from`, `to`, durée strictement positive `s` et `role` de l’axe. Par défaut, le joueur reste engagé vers la sortie. `both` à `true` autorise le demi-tour en tout point avec un temps symétrique. |
| `origins` | Pour chaque lieu de départ retenu, donner le budget de déplacement aller-retour `trip_s` et le nombre minimal d’excursions distinctes `min_trips`. |
| `routes` | Table facultative de traversées nommées. Chaque `path` liste tous les lieux successifs dans un sens autorisé. Indiquer `max_gap_s` et éventuellement `min_gap_s` et `min_fastest_s`. Ce dernier exige des extrémités distinctes. |

Deux liaisons opposées de temps différents décrivent deux engagements sans demi-tour au milieu. Pour un parcours réversible de pente asymétrique, placer des points de retournement explicites. Une carte à portes verrouillées doit omettre les liens indisponibles pour l’état testé.

## Lire les preuves

**Départs.** Chaque site annexe est évalué indépendamment. Le script additionne les temps minimaux aller et retour en respectant les sens de circulation. Il exclut le site de départ et le temps de jeu sur place. `trips_s` recense les excursions qui tiennent dans le budget, `too_far_s` celles qui le dépassent. `no_return` signale celles qui ne permettent pas de rentrer et `unreachable` celles qui ne sont pas atteignables. `TRIPS` indique un manque de sorties faisables. `ISOLATED` identifie les lieux qu’aucune origine ne peut atteindre.

**Lieux et axes.** À chaque lieu, `nearby_s` donne les sites accessibles dans le temps imparti, y compris une activité sur place. `kinds` donne les catégories distinctes. `refuge_s` donne le meilleur temps de repli, ou `null` si aucun refuge ne peut être atteint. Ce calcul d’accès local est à sens unique. Il reste distinct du budget aller-retour des origines.

À un instant de trajet *x* sur un axe de durée *L*, atteindre un site par la sortie coûte *L − x* plus le meilleur temps depuis cette sortie. Si le demi-tour est permis, le joueur peut aussi revenir en *x* et partir de l’entrée. Le script calcule les intervalles correspondant à chaque possibilité et réunit ceux d’un même site. Il contrôle tous les intervalles de durée positive où les choix sont constants. Un simple contact en un point intérieur ne constitue pas un intervalle. Les extrémités ont leur propre contrôle par lieu.

- `SPARSE` signale trop peu de sites accessibles, `CROWD` trop de sites, `VARIETY` trop peu de catégories et `REFUGE` un repli trop long ou impossible.
- Dans `links`, `ranges_s` localise ces anomalies en secondes depuis `from`. Placer les corrections sur la portion concernée, puis rechronométrer.
- `coverage_pct` mesure la part des secondes de liaison où le minimum de sites est atteint. Chaque liaison déclarée pèse une fois sa durée, même réversible ou isolée. Un taux de 100 % peut coexister avec des défauts de variété, de concentration, de repli ou de connectivité. `zones` donne un inventaire géographique, sans supposer que tous ses sites sont joignables.

**Traversées.** Seule la première visite de chaque site rencontré sur le chemin remet à zéro le compteur de cadence. Une annexe accessible par un détour n’interrompt pas la traversée. `GAP` couvre les longs intervalles, y compris avant le premier site et après le dernier. `CLUSTER` compare deux premières visites successives. `fastest_path` fournit un parcours minimal entre les extrémités. Sous le seuil facultatif, `SHORTCUT` révèle un chemin plus court que celui prévu et `SHORT` une traversée déjà trop courte. Sur une boucle, la cadence reste calculée et `fastest_s` vaut `null`.

## Exemple et contre-épreuves

Le delta fictif offre deux sorties depuis le Port en 200 s et trois depuis le Relais en 230 s. L’excursion du Relais au Verger prend 75 s à l’aller par la Cascade et 138 s au retour par les Ruines. La montée dure 254 s, la descente 191 s. L’intervalle le plus long de la montée atteint 96 s entre le Verger et les Ruines.

Modifier un paramètre à la fois dans une copie.

| Changement | Observation et intervention possible |
|---|---|
| Porter Halle → Verger de 92 à 140 s | Les deux extrémités restent animées. Entre 50 et 90 s, aucun site n’est accessible dans le budget du sentier. La couverture tombe à 90,31 %. Vérifier sur place si une bifurcation vers une activité existante est lisible. Contrôler aussi les deux alertes de cadence. |
| Ajouter une liaison orientée Halle → Relais de 30 s, rôle `sentier` | La montée peut être court-circuitée en 54 s par le Port, la Halle et le Relais. Vérifier le moment où ce passage doit s’ouvrir. |
| Limiter le budget du Relais à 210 s | Le Verger reste accessible, mais l’aller-retour de 213 s sort du budget. Chercher un chemin de retour cohérent. |

`audit(plan)` et le mode `--json` fournissent `name`, `status`, `issues` (avec `code` et `detail`), `origins`, `isolated`, `zones`, `nodes`, `links`, `coverage_pct` et `routes`. La commande sort avec 0 pour `within_model`, 1 pour `review`, 2 si le fichier ou le plan est invalide.

Le réseau suppose des durées fixes, des voies disponibles et une progression inchangée. Il ne valide ni la visibilité des accès, ni la qualité des activités, ni les dangers dynamiques. Rejouer les tronçons signalés depuis les deux approches praticables et vérifier que les traces de déplacement concordent avec les temps déclarés.
