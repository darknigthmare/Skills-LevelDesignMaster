# Régler les défis, la lecture et les reprises

Découper le niveau par situations jouables. Relever pour chacune le premier indice perceptible, la dernière entrée qui permet de réussir, la réponse disponible, le résultat et la reprise. Distinguer les éléments présents de ceux que le joueur doit traiter simultanément. Conserver la difficulté choisie et la configuration des contrôles dans le relevé.

Les chiffres suivants illustrent des hypothèses à éprouver sur le projet. Tester la configuration la plus chargée à la résolution minimale prévue, à la vitesse maximale autorisée et avec les aides proposées. Vérifier les éléments masqués par le HUD, les effets ou la caméra. Pour un jeu sans fin, comparer plusieurs fenêtres de partie et le passage de l’une à l’autre.

## Rythme et geste musical

- Régler les séquences selon le tempo du morceau autorisé, les gestes par main, les changements de voie et les temps de relâchement. Aligner notes, zones de frappe et indices de maintien. Réserver les effets de scène à l’arrière-plan et garder lisible la prochaine entrée après une erreur.
- À 120 pulsations/min, une pulsation dure 500 ms. Deux gestes également espacés par pulsation donnent un intervalle de 250 ms. Sur 4 mesures à 4 temps, cela produit 32 gestes en 8 s. Vérifier la répartition entre mains, surtout lors d’un maintien simultané.
- Mesurer décalage d’entrée et dérive au début, au milieu et à la fin. Tester la calibration, les commandes remappées, une reprise au milieu d’un maintien et une section rapide après ralentissement. Conserver une lecture visuelle quand l’audio est peu audible.

## Tir sur rails et galerie de tir

- Tracer le parcours de caméra et le temps de présence utile de chaque cible à l’écran. Installer les adversaires aux fenêtres, sorties et abris crédibles. Éviter qu’un mouvement de caméra, une rambarde ou un effet de destruction efface le signal d’une attaque.
- Si la caméra offre 2,4 s de tir et qu’il faut 0,6 s par cible, acquisition comprise, quatre cibles occupent toute la fenêtre. Un rechargement de 0,9 s n’en laisse traiter que deux entièrement. Décaler l’entrée suivante ou offrir une esquive si le joueur arrive chargeur vide.
- Refaire la séquence sans mémoriser les entrées, avec l’arme lente puis en coopération. Vérifier les angles morts, les tirs avant apparition, les cibles civiles, le score partagé et la fin d’une vague après disparition d’une cible.

## Shoot ’em up et esquive de projectiles

- Dimensionner chaque motif avec la zone de collision réelle, la vitesse latérale et les voies déjà occupées par les autres attaques. Écarter les objets de décor ressemblant à des tirs. Placer les bonus de manière à rendre le détour lisible avant que la voie ne se ferme.
- Un passage de 24 px entre les bords de deux tirs laisse 16 px de marge totale à un personnage dont la collision mesure 8 px de large. S’il doit se décaler de 72 px à 180 px/s, réserver au moins 0,4 s de mouvement, en plus de la lecture et du délai de commande.
- Suivre une trajectoire continue à travers plusieurs motifs superposés. Tester les bords, le changement de direction, l’écran saturé et la réapparition sans bonus. Vérifier les passages en mouvement entre deux images de simulation.

## Hordes, survivors et défense mobile

- Budgéter séparément arrivées par seconde, ennemis vivants, attaquants au contact, tireurs et effets persistants. Répartir les entrées selon les accès praticables. Laisser un dégagement lisible entre les obstacles et une possibilité de quitter une poche avant sa fermeture.
- Avec 6 arrivées/s et 4 éliminations/s, prévoir 60 ennemis supplémentaires en 30 s si aucun ne disparaît autrement. Vérifier la dette de vagues au plafond d’entités. Éviter de libérer toutes les apparitions différées sur une seule image.
- Tester un personnage lent, une amélioration défavorable, une stratégie immobile et une fuite en bord de carte. Relever le premier encerclement inévitable, les objets de progression inaccessibles et le coût des collisions au pic de densité.

## Action roguelite et donjon procédural

- Préparer les embranchements avant de remplir les salles. Attribuer à chaque salle un rôle, des entrées compatibles, une récompense et des groupes d’ennemis dont les attaques se complètent. Protéger l’arrivée et l’espace de repli des objets aléatoires.
- Sur 12 salles générées dont 7 seulement sont obligatoires, budgéter le parcours direct sur ces 7. À 50 s chacune et 10 s par transition entre elles, il donne 410 s actives si les liaisons sont jouées. Placer la première adaptation de personnage avant le premier test de spécialisation.
- Comparer les routes courtes et longues sur des graines conservées. Refuser une clé derrière son verrou, un choix sans contrepartie ou une victoire nécessitant une récompense rare. Rejouer sans amélioration permanente, puis avec les capacités qui franchissent les murs ou les fossés.

## Puzzle sur grille et blocs

- Mesurer dimensions utiles, cases occupées, pièces disponibles, coups légaux et profondeur de la solution. Placer chaque obstacle pour contraindre une manœuvre identifiable. Séparer visuellement cases décoratives, obstacles et emplacements valides.
- Sur une grille de 8 × 8 avec 14 cases fixes, il reste 50 cases libres. Tester si une pièce droite de 4 cases peut réellement entrer, tourner et atteindre sa cible. Une surface libre morcelée peut supprimer tout placement.
- Vérifier une solution avec les règles exactes, y compris gravité, rotation et ordre de pioche. Tester les états sans coup, la dernière case, les cascades et l’annulation. Prévoir une détection d’impasse ou une reprise courte selon le contrat du jeu.

## Récit interactif, enquête et horreur par interface

- Cartographier les informations détenues, les indices à relier et les conséquences de chaque choix. Placer les preuves là où leur auteur les aurait laissées. Distinguer archives secondaires, alertes et interactions de progression. Garder une voie de retour pendant une intrusion visuelle.
- Si une enquête demande trois faits, répartir par exemple une date dans un registre, une identité dans une photographie et un lieu sur un plan. Si le registre peut être détruit, donner une autre source de date ou assumer une branche d’échec annoncée.
- Lire les preuves dans le désordre, fermer un écran pendant une alerte, refuser une action puis recharger. Tester le chemin le plus court, le joueur qui lit tout et l’absence de son. Séparer lecture utile, recherche de commande et attente imposée.

## Party game et mini-jeux

- Compter les postes accessibles par participant, les commandes simultanées, le temps de compréhension et l’attente après élimination. Répartir les accessoires selon les gestes. Dégager l’espace nécessaire aux silhouettes, curseurs et indicateurs de joueur.
- Pour 4 joueurs face à 2 postes individuels de 15 s, deux rotations demandent 30 s hors transition. Tester des rôles simultanés ou un moyen d’agir pendant l’attente. En compétition, vérifier l’effet de l’ordre de passage sur l’apprentissage.
- Essayer les effectifs extrêmes, deux joueurs ciblant le même objet, une déconnexion, une égalité et une revanche immédiate. Vérifier que la rotation change la situation et que le perdant peut comprendre la cause de son échec.

## Sport et jeu d’équipe

- Dimensionner terrain, cages et zones de remise en jeu selon vitesse, portée de passe, temps de possession et nombre de joueurs. Placer bancs et public hors des dégagements. Donner aux rôles offensifs et défensifs des trajectoires qui se croisent sans se confondre.
- Une balle lancée à 20 m/s sur 24 m sans ralentissement arrive en 1,2 s. Un défenseur à 6 m/s peut couvrir au mieux 7,2 m pendant ce vol. Vérifier l’angle d’interception réel, le temps de réaction et la portée du geste.
- Inverser les côtés, varier le nombre d’équipiers et essayer une longue passe dès l’engagement. Tester les rebonds de bord, les joueurs hors champ, la récupération après un but et les collisions près de la cible.

## Runner et parcours à vitesse imposée

- Convertir la vitesse en distance de préavis. Ajouter au temps de lecture le changement de voie, l’animation incompressible et la récupération du geste précédent. Orienter les objets à collecter vers une route cohérente. Garder les obstacles lisibles après les virages et les sorties de tunnel.
- À 12 m/s avec 0,5 s de lecture et 0,35 s de décalage, le signal doit être visible au moins 10,2 m avant le contact dans ce modèle. À 18 m/s, il faut 15,3 m. Recalculer les enchaînements lors des accélérations.
- Tester chaque transition de segments depuis toutes les voies autorisées, y compris en plein saut. Chercher une suite d’actions réalisable et contrôler la reprise après collision. Une succession d’obstacles franchissables isolément peut devenir impossible.

## Combat de boss et enchaînement de phases

- Estimer les fenêtres d’attaque réellement accessibles par style de jeu. Déduire l’espace du balayage des attaques, de l’esquive et du recul caméra. Placer couvert, ressources et invocations selon la phase qui les utilise. Annoncer la destruction d’un abri avant qu’il ne devienne dangereux.
- Pour 900 points de vie et 150 dégâts par ouverture complète, compter six ouvertures réussies. Si elles reviennent toutes les 12 s et que la première arrive à 4 s, la sixième débute à 64 s, hors transitions. Recalculer pour une arme lente et un joueur qui rate une ouverture sur deux.
- Combiner le coup de zone et les ennemis secondaires au moment le plus défavorable. Vérifier une réponse viable depuis le bord, une fin de phase accélérée, une mort pendant la transition et la reprise sans consommables. Corriger la composition ou le signal d’attaque avant d’allonger les invulnérabilités.
