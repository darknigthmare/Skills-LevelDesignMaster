---
name: level-design-master
description: Concevoir, agrandir, implémenter et tester des niveaux et systèmes de jeu 2D, 2.5D, 3D, VR ou AR. Utiliser pour level design, LD, maps, missions, FPS, circuits, arènes, mondes ouverts, builders, gestion, stratégie, TCG, RPG, arcade, rythme, puzzles, procédural et jeux hybrides. Comparer des niveaux de référence et analyser les retours joueurs. Déclencher aussi pour dosage et placement des props, ennemis, PNJ, butin, bâtiments, obstacles ou cartes, cohérence du gameplay, difficulté, progression, playtests, « niveau microscopique », « trop condensé », « durée de vie », « agrandis la map » ou « qualité AAA » appliquée au jeu. Écarter les tâches sans rapport avec une expérience jouable.
---

# Level Design Master

Faire vivre une progression complète à la vitesse réelle du personnage. Définir ce que le joueur doit percevoir, décider et accomplir entre le départ et la fin. Répondre dans la langue du projet ou de l’utilisateur. Pour une création ou une refonte complète, renseigner la [fiche de niveau](assets/brief.md) ou son équivalent déjà présent dans le projet.

## 1. Choisir les règles qui s’appliquent

Identifier la boucle réellement demandée, la caméra, l’unité de progression et les conditions de réussite ou de sortie. Choisir seulement les familles pertinentes. Pour un hybride, séparer les modes puis tester leurs transitions avec les mêmes stocks, pouvoirs et états.

| Si le joueur doit… | Consulter | Examiner en priorité |
| --- | --- | --- |
| Parcourir, viser, sauter, conduire, s’échapper, combattre ou résoudre en VR | [Parcours et affrontements](references/genres.md) | Distances, portées, visibilité, temps de réponse et reprises |
| Bâtir, gérer, survivre, commander, lancer des dés, jouer des cartes ou planifier des tours | [Systèmes et stratégie](references/systemes.md) | Emplacements, économie, cadence, ordre des choix, réponses adverses |
| Réagir en rythme, esquiver, résoudre une grille, enquêter ou enchaîner des manches | [Arcade et séquences](references/arcade.md) | Fenêtres d’action, signaux, vagues, règles et conséquences |
| Voler, changer d’échelle ou d’époque, jouer avec le GPS, décorer, collectionner, pêcher, automatiser ou transformer le terrain | [Situations particulières et hybrides](references/hybrides.md) | Contraintes de l’espace, diversité utile, persistance, simulation |

Pour un genre absent, décrire une séquence réelle en cinq points. Que sait le joueur, que peut-il faire, qu’est-ce qui s’y oppose, comment voit-il l’effet et que peut-il faire ensuite ? Tester une option viable, un choix différent et la récupération après erreur. Remplacer les ennemis par des contraintes crédibles si l’expérience est pacifique.

## 2. Établir le diagnostic

Pour un hybride, `python scripts/corpus.py --croiser cartes tirs --probleme choix` propose deux références et signale les analogies hors diagnostic. Adapter les familles. Pour dimensionner ou départager deux solutions, consulter l’[atelier comparatif de l’atlas](references/atelier-atlas.md). Choisir une mesure applicable, remplacer les valeurs fictives, préciser leur origine et vérifier en jeu la cause de l’écart. Les calculs ne certifient pas la qualité du niveau.

Quand un raccourci, une dépense ou un objectif peut changer l’issue, modéliser le chemin dans le [studio de parcours](references/studio-parcours.md). Avec Node, utiliser `node scripts/atlas_routes.js --analyser plan.json`. Sans Node, ouvrir le studio dans l’atlas ou relever les états à la main. Partir du niveau chargé, comparer la route gagnante rapide, le chemin avec attentes et une reprise. Rejouer les impasses avec la même réserve. Garder les budgets du projet, puis vérifier la modification en jeu.

Pour une création, une refonte ou une comparaison, consulter le [corpus de jeux](references/corpus.md) sur le problème identifié. Choisir une situation du même genre et une approche complémentaire, par exemple `python scripts/corpus.py --probleme respiration --limite 2`. Distinguer observation, avis individuel et hypothèse. Transposer une décision dans une situation originale, préciser ce qui ne convient pas à ce jeu et tester la variante contre le niveau initial. Ne pas déduire une durée ou un quota universel de ces références.

Pour une mission complète ou plusieurs systèmes liés, utiliser [l’atelier de mission](references/estuaire.md) comme fil conducteur. Si des outils de quêtes, de fidélité, de cartographie, de rendu ou de production d’assets existent, préparer les [échanges ciblés](references/partenaires.md) à partir des entrées locales du jeu.

- Lire les consignes du projet, la bible, la scène chargée par le jeu, ses dépendances et les tests. Identifier la source éditable, le contrôleur, les déclencheurs, les sauvegardes et le générateur éventuel. Vérifier qu’une scène de test ou un plafond du générateur ne remplace pas le niveau prévu.
- Distinguer une salle, une séquence, une mission complète et un monde persistant. Relever le genre, le mode, le public, la difficulté, les pouvoirs disponibles et les contraintes de fidélité. Choisir les mesures du [profil de jeu](references/genres.md).
- Pour un jeu sans trajet, remplacer le plan de circulation par les états d’une partie, les choix légaux, les prérequis, les coûts et les conséquences. Mesurer les tours, les demandes simultanées, le nombre de décisions ou le temps par séquence. Passer directement à la section 4 après avoir défini ces cibles. Ne pas imposer de parcours ou de métrage à une partie de cartes.
- Pour un parcours, relever unités, taille du joueur, vitesse soutenue, vitesse rapide réellement tenable, saut, portée d’interaction, caméra, visibilité et collisions. Chronométrer un trajet connu en jeu si possible. Échantillonner à pied, en véhicule ou avec les pouvoirs les plus rapides utilisables à cet instant.
- Tracer le chemin praticable du premier contrôle à la condition de fin. Repérer départs, sorties, raccourcis, objectifs simultanément visibles, activables ou atteignables depuis le même abri. Mesurer aussi le trajet qui ignore tout le facultatif. Pour un existant, conserver cet état initial pour comparaison.

## 3. Fixer la durée et en déduire l’espace

Tester le parcours avec [les mobilités acquises](references/raccourcis.md), y compris équipement facultatif, charges, changements de véhicule et voyage rapide. Sur un jeu de gestion ou de cartes, [isoler le temps utile](references/engagement.md) et vérifier que les options changent les conséquences à coût comparable. Ne pas additionner des actions parallèles.

Pour une mission longue, [composer les séquences et valoriser les détours](references/expedition.md). Comparer la durée principale au chemin rapide avec toutes les capacités accessibles. Vérifier ce que chaque récompense change plus tard. Corriger les trous de progression dans les sources jouées.

Si une mission est trop courte ou condensée, suivre la [méthode d’agrandissement et de vérification](references/production.md). À partir du niveau existant, comparer plusieurs séquences jouables, exporter la proposition retenue et l’implémenter dans la source du jeu. Relever ensuite le vrai tracé, les repères et les populations après chargement. Vérifier la durée de la branche la plus courte sans additionner les variantes ni les quêtes annexes. Conserver les contraintes du projet, en particulier les lieux à l’échelle réelle.

Privilégier la demande, les contraintes établies et les relevés de niveaux comparables du projet. Si rien ne fixe l’échelle, choisir et annoncer une hypothèse révisable pour avancer. Pour une **mission complète d’action solo à pied** sans autre indication, essayer 20 à 28 minutes actives en découverte et vérifier tout passage direct sous 9 minutes. Réserver ce point de départ à ce cas. Le remplacer dès qu’une meilleure indication existe. Respecter les séquences brèves voulues et les itinéraires experts intentionnels.

1. Budgéter séparément le parcours principal en découverte, la traversée rapide autorisée et l’exploration avec ses détours et retours. Isoler attente, cinématique, chargement, mort et répétition. Compter une course sous le feu une seule fois.
2. Décomposer la durée visée en déplacements et actions jouables distinctes. Pour chaque séquence, préciser intention, repère, décision, état modifié, coût en temps et issue. Appuyer les durées sur des mesures, un analogue ou une fourchette explicitement hypothétique.
3. Calculer par mode `distance praticable = secondes de déplacement seul × vitesse effective`. Additionner les segments. Comparer à la longueur suivie au sol ou sur les plateformes. Pour une surface imposée, travailler les transitions, interactions et changements d’état. Préserver les coordonnées du 1:1.
4. Si les actions n’existent pas dans le jeu, les réserver au prévisionnel. Vérifier la marge si les actions prennent la moitié du temps, si la plus longue est évitée et si un débutant utilise le moyen de déplacement le plus rapide dès son acquisition. Refaire le calcul pour chaque alternative importante en la plaçant dans `main`. Ne jamais gonfler les temps ou baisser la cible pour valider un niveau trop court. Suivre le [cas chiffré du port](references/port.md) pour passer du budget à un tracé.

Avant de figer les volumes, calculer une **fourchette de longueur par phase** avec le [dimensionnement](references/dimensionnement.md) et [l’exemple à pied et en vedette](assets/scope.json). Faire varier la durée des actions et la fraction coupée par les raccourcis. Si aucune longueur ne convient, revoir l’enchaînement. Vérifier les marges sur un tracé provisoire avant de produire le décor. Le nombre de mètres de parcours ne fixe ni la surface du monde ni sa qualité.

## 4. Composer le lieu ou la partie

Comparer la distribution sur la carte à [ce qui est visible en avançant](references/pression.md). Rejouer les abords du départ, la fenêtre avec le plus de menaces simultanées et le retour au calme. Si le joueur peut tout activer depuis le même endroit, répartir les décisions avant de charger le décor.

Pour un lieu vertical, [mesurer les étages et les gabarits](references/etages.md) dans l’unité du moteur et rejouer les pannes. Pour un lieu peuplé, [calculer le mobilier utile puis simuler les occupations](references/vie.md) sur la même grille. Pour les transformations durables, [rejouer une crise et ses sauvegardes](references/crise.md), y compris après perte d’un accès.

Pour un secteur au sol, produire un premier volume testable avant la décoration finale. Si une grille convient, créer une [maquette jouable](references/maquette.md) à partir des lieux, vitesses, portes, objectifs et dimensions du projet. Générer les groupes d’objets par fonction, contrôler les positions des gardes après pose du mobilier et rejouer au moins une variante de trajet. Si le moteur possède déjà un générateur, mesurer sur ses propres sorties [ce que les objectifs ajoutent au parcours](references/detours.md). Réintégrer le résultat dans les scènes chargées si la tâche porte sur le jeu. L’exemple du port illustre une séquence locale.

- Avant de placer un élément, définir sa fonction, sa position ou condition d’apparition, sa quantité utile et sa durée de présence. Renseigner un minimum, une cible et un plafond justifiés par zone et par phase. Distinguer quantité placée, visible, simultanément active et accessible. Consigner ce qui doit rester vide ou calme.
- Pour les [props, ennemis, civils et ressources](references/population.md), placer d’abord les éléments indispensables, réserver l’espace des mouvements, puis composer les détails. Relier support, orientation, usage, usure et voisinage. Une caisse de livraison appartient à une chaîne de manutention. Garder libres l’ouverture de la porte, le passage du chariot et la vue sur le prochain objectif.
- Pour les rencontres, déterminer l’intention du groupe, ses rôles, son accès à l’information, le premier danger lisible, la réponse disponible et l’issue. Dimensionner le pic simultané en simulant les survivants de la vague précédente. Contrôler bruit, lignes de tir, renforts, recouvrement des attaques et sécurité du retour. Distinguer les populations simulées au loin des acteurs au contact.
- Pour les [parties et réseaux économiques](references/economie.md), construire un scénario complet avec les règles du projet. Examiner la première action viable, le coût de la mauvaise décision, les conditions adverses, la récupération et la fin. Tester la pire ouverture légale. Modifier une variable à la fois et vérifier les effets indirects sur les autres stratégies.

Quand les actions se chevauchent, vérifier une **suite complète de réponses**. Une esquive possible isolément peut être incompatible avec la récupération de la parade précédente. Pour les choix par tours, reproduire aussi une ouverture légale qui compromet la suite. Décider si cette conséquence est annoncée, récupérable ou volontairement terminale.

Quand tout paraît condensé, échantillonner le départ, les carrefours, les deux côtés des portes et les reprises. Distinguer ce que le joueur aperçoit, comprend et peut déjà utiliser. Comparer à quantité égale deux placements de ressources sur le sol praticable. Vérifier la zone qui perd le plus de temps et les stocks avant l’obstacle suivant. Dans un monde ouvert, examiner aussi le milieu des liaisons et le retour depuis les activités. Réserver les longues respirations aux endroits qui en ont besoin.

## 5. Construire l’expérience complète

- Organiser l’entrée, la découverte d’une règle, un choix, son approfondissement, une rupture, une combinaison exigeante et une résolution. Adapter cet ordre au jeu. Donner à chaque secteur une silhouette, une fonction et un effet sur la suite. Ménager des respirations lisibles.
- Dans un espace navigable, esquisser les connexions et les vues en plan et en hauteur. À chaque seuil, définir ce qui attire, ce qui bloque et ce que le joueur peut tenter. Montrer une destination lointaine sans exposer toutes les solutions. Pour les systèmes de jeu, construire à la place une partie jouable de la mise en place jusqu’à la résolution avec changements de ressources et sauvegarde si prévue.
- Pour une demande de réalisation, modifier les scènes, données ou règles de génération réellement utilisées. Construire d’abord **tout le parcours jouable** avec volumes simples, accès, objectifs, transitions, reprises et sortie fonctionnelle. Lancer depuis l’entrée normale du jeu. Si seule une étude est demandée, fournir le tracé coté, les états, les durées et les essais prévus.
- Si l’espace manque, ajouter une phase qui change la façon de jouer, redistribuer les actions et reconnecter les secteurs. Si une portion est vide, la raccourcir ou y installer une lecture de terrain, un choix ou une anticipation. Éviter les couloirs rallongés, la marche ralentie, les ennemis plus résistants, les vagues copiées et les portes à minuterie pour gagner des minutes.
- Vérifier les dimensions locales avec caméra, ennemis et alliés avant de détailler matériaux, lumière, son, décors et effets. Préserver les repères et les voies de circulation. Si la production doit être découpée, conserver le plan complet et distinguer ce qui est jouable, provisoire et absent.
- Pour du procédural, générer d’abord le chemin critique et ses dépendances, puis les branches et l’habillage. Mesurer plusieurs graines fixes et des cas extrêmes. Conserver les graines en échec, corriger la règle et vérifier les raccords entre zones chargées.

## 6. Tester, corriger et rejouer

Pour une création ou refonte complète, livrer une version jouable de bout en bout avec ses choix, échecs et reprises. Relier les séquences dans le moteur demandé. Mesurer le chemin principal et le plus rapide sur cette version. Si le relevé manque la cible, développer un secteur jouable ou une nouvelle contrainte de décision, puis refaire le même test. Documenter les budgets non mesurés. Utiliser les [essais comparés](references/essais.md) comme protocole adaptable. Le [cas nautique](references/traversee.md) illustre la démarche pour une course à étapes.

Sur une maquette en grille, utiliser le [directeur de qualité](references/directeur.md) pour explorer, identifier les erreurs, proposer la correction autorisée la moins coûteuse et la rejouer sur des essais réservés. Si le jeu doit être modifié, reporter la correction dans ses données sources puis valider la scène réellement chargée. Ne jamais présenter les traces synthétiques comme des parties humaines.

Pour une durée suspecte, chercher d’abord la fin la plus rapide et les commandes répétables depuis un seul endroit. Distinguer une aide volontaire, un raccourci de maîtrise et un contournement involontaire. Mesurer ensuite les tentatives en découverte. La [revue des essais en jeu](references/terrain.md) relie ces mesures au placement des objectifs, aux vues chargées, aux déplacements, aux renforts et aux commandes propres à chaque genre.

Selon la mécanique, ouvrir les contrôles d’[abris](references/abris.md), de [rondes](references/patrouilles.md), de [chargement à grande vitesse](references/chargement.md), de [portes de circuit](references/portes.md), de [parcelles constructibles](references/parcelles.md) ou de [tours de cartes](references/tours.md). Pour comparer un projet au jeu chargé, voir la [capture depuis le moteur](references/scene.md) et le [cas des îlots](assets/review-production.json).

Choisir les contrôles applicables. Pour les parcours à départ et fin, utiliser le [contrat des plans](references/audit.md) avec le [prototype](assets/before.json), la [mission remaniée](assets/after.json), le [metroidvania avec dash](assets/metroidvania.json) ou le [puzzle VR](assets/vr.json). Pour les volumes et quantités, voir le [plan du quai](assets/population.json). Pour les coûts et prérequis, examiner la [colonie](assets/builder.json) ou le [duel de cartes](assets/cards.json). Produire les données du projet à partir des sources réelles disponibles. Garder les exemples intacts. Résoudre les chemins depuis ce dossier de skill et passer les fichiers du jeu par chemin absolu.

Avec Python 3.9+, lancer `python scripts/OUTIL.py FICHIER.json --json` depuis ce dossier. Conserver les modules voisins à la même révision. Si Python manque, appliquer le contrôle pertinent à la main en précisant ses limites.

| Question | Outil et entrées | Preuve recherchée |
| --- | --- | --- |
| Quelle longueur prévoir ? | `scope` | Fourchette par phase aux vitesses du jeu |
| Le niveau est-il comprimé ou artificiellement long ? | `audit` | Sortie rapide, branche bloquée, objectifs groupés, trajets répétés sans nouveau jalon |
| La voie reste-t-elle praticable ? | [`grid`](references/grille.md) · [pompes](assets/grid.json) | Comparer le gabarit réel à un petit gabarit et essayer sans mobilier en cas de blocage |
| Les quantités et implantations sont-elles justifiées ? | `population` | Emprises 2D ou 3D, supports, accès, pics actifs et replis |
| Peut-on tout activer depuis le même abri ? | [`sightlines`](references/visibilite.md) · [postes](assets/sightlines.json) | Distinguer lecture, interaction, occultation et première exposition au danger |
| Les ressources se concentrent-elles au départ ? | [`coverage_map`](references/couverture.md) · [implantation](assets/coverage.json) | Mesurer depuis le sol praticable et comparer deux variantes avec `compare_coverage.py` |
| Le monde reste-t-il intéressant entre deux lieux ? | [`world`](references/monde.md) · [vergers](assets/world.json) | Détecter les intervalles vides, les refuges trop éloignés et les sorties sans retour |
| Le joueur peut-il finir sans un détour censé être facultatif ? | [`supplies`](references/ressources.md) · [marais](assets/supplies.json) | Rejouer avec réserve basse, chiffrer les prises utiles et leurs emplacements |
| Peut-on répondre aux attaques ? | [`encounters`](references/rencontres.md) · [quai](assets/encounters.json) | Vérifier signal, énergie et récupération sur toute la séquence |
| Le circuit est-il lisible à pleine vitesse ? | [`racing`](references/course.md) · [anneau](assets/racing.json) | Chrono, freinage, annonce et largeur de dépassement |
| Peut-on progresser après un autre achat ou une riposte ? | `economy` puis [`choices`](references/choix.md) · [parade](assets/choices.json) | Comparer partie de référence, impasses et réponses adverses |
| Rythme | [`pacing`](references/rythme.md) · [exemple](assets/pacing.json) | Repérer les longues pauses entre décisions, les actions répétées et le retour trop rapide d’un pic de pression |
| Reprises | [`checkpoints`](references/reprises.md) · [exemple](assets/checkpoints.json) | Calculer où reprendre, combien de temps on rejoue et quels états ont changé au chargement |
| Génération | [`seeds`](references/graines.md) · [exemple](assets/seeds.json) | Comparer des graines rejouées à profil constant et retrouver celle qui bloque, se répète ou dépasse le budget |
| Main de départ | [`openings`](references/ouvertures.md) · [exemple](assets/openings.json) | Comparer les chances de réunir une combinaison au tirage, après correction et après les pioches |
| Sauts | [`jumps`](references/sauts.md) · [exemple](assets/jumps.json) | Mesurer le temps laissé pour sauter en tenant compte des obstacles et de la réception |
| Déplacement 3D | [`clearance`](references/gabarits.md) · [exemple](assets/clearance.json) | Vérifier gabarit, paliers, postures et pente dans les deux sens |
| Placement | [`staging`](references/implantation.md) · [exemple](assets/staging.json) | Répartir accessoires, PNJ et ennemis sur des supports compatibles en préservant les passages |
| Départs multijoueurs | [`spawns`](references/departs.md) · [exemple](assets/spawns.json) | Comparer les temps d’accès, les sorties indépendantes et la première menace pour chaque profil |
| Extraction | [`extraction`](references/extraction.md) · [exemple](assets/extraction.json) | Attribuer les places et vérifier le temps de maintien continu malgré les interruptions |
| Logistique | [`logistics`](references/logistique.md) · [exemple](assets/logistics.json) | Mesurer le premier lot, le débit et les retards de transport avant l’échéance |
| Que s’est-il réellement passé ? | [`playtests.py PLAN.json PARTIES.json`](references/playtest.md) · [parties](assets/runs.json) | Découverte, trajet direct et détours séparés par source, y compris les abandons |
| Le plan correspond-il au moteur ? | [`traces.py PLAN.json TRACES.json`](references/traces.md) · [reprise](assets/traces.json) | Repérer raccourcis inconnus, jalons oubliés, temps annulé ou état mal restauré |

Pour une refonte, plusieurs contrôles ou plusieurs graines, suivre la [revue de projet](references/revue.md). Partir du [manifeste](assets/review.json) et ne garder que les cas pertinents. Consigner les mesures initiales, fixer les cibles puis relancer après correction. Comparer les temps du même parcours, du même mode et de la même difficulté. Pour un jeu sans fin unique, mesurer des séquences représentatives.

Pour ces [dix situations](assets/review-ten.json), partir du défaut observé. Si la durée convient mais que le lieu semble condensé, superposer rythme et plan avec `match_route`. Tester le chemin le plus rapide et la possibilité de répondre depuis l’entrée. Pour peupler un lieu, marquer les voies à garder libres, proposer une implantation, puis vérifier visibilité, praticabilité et rencontres sur la scène réellement chargée. Ne jamais présenter une estimation, une graine synthétique ou une combinaison de cartes comme une partie jouée.

```sh
python scripts/review.py REVUE.json --json --html rapport.html
```

Le code 0 s’applique aux contrôles demandés, 1 aux points à examiner et 2 aux entrées invalides ou limites techniques. Si une recherche s’interrompt, garder son résultat incertain. Reproduire le premier écart en jeu. Garder les parties synthétiques séparées des captures de la version jouable.

Corriger en priorité les impossibilités de finir, raccourcis involontaires et reprises cassées. Traiter ensuite compression, rythme, orientation, difficulté, accessibilité et performances. Refaire le même parcours et un trajet voisin après chaque correction significative. Ne jamais déduire une qualité commerciale d’un calcul de distance ou d’un code de sortie.

## 7. Rendre un bilan vérifiable

Présenter le périmètre et les fichiers modifiés, puis un tableau cible / avant / après / source avec les mesures pertinentes du genre. Inclure les quantités et emplacements modifiés, les pics de pression, les choix possibles, les écarts et leur justification. Indiquer les changements vécus par le joueur et les essais passés ou bloqués. Distinguer **mesuré en jeu**, **simulé**, **estimé** et **inconnu**. Si le moteur ne tourne pas ou si personne n’a découvert le niveau à l’aveugle, préciser exactement ce qui reste à éprouver.
