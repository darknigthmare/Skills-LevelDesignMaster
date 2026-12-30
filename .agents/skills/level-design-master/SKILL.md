---
name: level-design-master
description: Concevoir, agrandir, implémenter et tester des niveaux de jeu 2D, 3D ou VR. Utiliser pour level design, LD, game maps, missions, chapitres, donjons, circuits, arènes, mondes ouverts, génération procédurale, blockout, progression, pacing et playtests. Déclencher aussi pour « niveau microscopique », « tout est condensé », « trop court », « agrandis la map », « durée de vie », « qualité AAA » appliquée aux niveaux, ou « level too small ». Écarter les cartes de données, les menus et le niveau statistique d’un personnage.
---

# Level Design Master

Faire vivre une progression complète à la vitesse réelle du personnage. Définir ce que le joueur doit percevoir, décider et accomplir entre le départ et la fin. Répondre dans la langue du projet ou de l’utilisateur. Pour une création ou une refonte complète, renseigner la [fiche de niveau](assets/brief.md) ou son équivalent déjà présent dans le projet.

## 1. Établir le diagnostic avant de déplacer les murs

- Lire les consignes du projet, la bible, la scène chargée par le jeu, ses dépendances et les tests. Identifier la source éditable, le contrôleur, les déclencheurs, les sauvegardes et le générateur éventuel. Vérifier qu’une scène de test ou un plafond du générateur ne remplace pas le niveau prévu.
- Distinguer une salle, une séquence, une mission complète et un monde persistant. Relever le genre, le mode, le public, la difficulté, les pouvoirs disponibles et les contraintes de fidélité. Choisir les mesures du [profil de jeu](references/genres.md).
- Relever unités, taille du joueur, vitesse soutenue, vitesse rapide réellement tenable, saut, portée d’interaction, caméra, visibilité et collisions. Chronométrer un trajet connu en jeu si possible. Échantillonner à pied, en véhicule ou avec les pouvoirs les plus rapides utilisables à cet instant.
- Tracer le chemin praticable du premier contrôle à la condition de fin. Repérer départs, sorties, raccourcis, objectifs simultanément visibles, activables ou atteignables depuis le même abri. Mesurer aussi le trajet qui ignore tout le facultatif. Pour un existant, conserver cet état initial pour comparaison.

## 2. Fixer la durée et en déduire l’espace

Privilégier la demande, les contraintes établies et les relevés de niveaux comparables du projet. Si rien ne fixe l’échelle, choisir et annoncer une hypothèse révisable pour avancer. Pour une **mission complète d’action solo à pied** sans autre indication, essayer 20 à 28 minutes actives en découverte et vérifier tout passage direct sous 9 minutes. Réserver ce point de départ à ce cas. Le remplacer dès qu’une meilleure indication existe. Respecter les séquences brèves voulues et les itinéraires experts intentionnels.

1. Budgéter séparément le parcours principal en découverte, la traversée rapide autorisée et l’exploration avec ses détours et retours. Isoler attente, cinématique, chargement, mort et répétition. Compter une course sous le feu une seule fois.
2. Décomposer la durée visée en déplacements et actions jouables distinctes. Pour chaque séquence, préciser intention, repère, décision, état modifié, coût en temps et issue. Appuyer les durées sur des mesures, un analogue ou une fourchette explicitement hypothétique.
3. Calculer par mode `distance praticable = secondes de déplacement seul × vitesse effective`. Additionner les segments. Comparer à la longueur suivie au sol ou sur les plateformes. Pour une surface imposée, travailler les transitions, interactions et changements d’état. Préserver les coordonnées du 1:1.
4. Si les actions n’existent pas dans le jeu, les réserver au prévisionnel. Vérifier la marge si les actions prennent la moitié du temps, si la plus longue est évitée et si un débutant utilise le moyen de déplacement le plus rapide dès son acquisition. Refaire le calcul pour chaque alternative importante en la plaçant dans `main`. Ne jamais gonfler les temps ou baisser la cible pour valider un niveau trop court. Suivre le [cas chiffré du port](references/port.md) pour passer du budget à un tracé.

## 3. Dessiner puis construire le niveau entier

- Organiser l’entrée, la découverte d’une règle, un choix, son approfondissement, une rupture, une combinaison exigeante et une résolution. Adapter cet ordre au jeu. Donner à chaque secteur une silhouette, une fonction et un effet sur la suite. Ménager des respirations lisibles.
- Esquisser les connexions et les vues en plan et en hauteur. À chaque seuil, définir ce qui attire, ce qui bloque et ce que le joueur peut tenter. Montrer une destination lointaine sans exposer toutes les solutions. Distinguer le passage risqué, le détour utile et la simple répétition.
- Pour une demande de réalisation, modifier les scènes, données ou règles de génération réellement utilisées. Construire d’abord **tout le parcours jouable** avec volumes simples, accès, objectifs, transitions, reprises et sortie fonctionnelle. Lancer depuis l’entrée normale du jeu. Si seule une étude est demandée, fournir le tracé coté, les états, les durées et les essais prévus.
- Si l’espace manque, ajouter une phase qui change la façon de jouer, redistribuer les actions et reconnecter les secteurs. Si une portion est vide, la raccourcir ou y installer une lecture de terrain, un choix ou une anticipation. Éviter les couloirs rallongés, la marche ralentie, les ennemis plus résistants, les vagues copiées et les portes à minuterie pour gagner des minutes.
- Vérifier les dimensions locales avec caméra, ennemis et alliés avant de détailler matériaux, lumière, son, décors et effets. Préserver les repères et les voies de circulation. Si la production doit être découpée, conserver le plan complet et distinguer ce qui est jouable, provisoire et absent.
- Pour du procédural, générer d’abord le chemin critique et ses dépendances, puis les branches et l’habillage. Mesurer plusieurs graines fixes et des cas extrêmes. Conserver les graines en échec, corriger la règle et vérifier les raccords entre zones chargées.

## 4. Tester, corriger et rejouer

Utiliser le [contrat des plans](references/audit.md) pour les parcours à départ et fin. Partir du [prototype](assets/before.json), de la [mission remaniée](assets/after.json), du [metroidvania avec dash](assets/metroidvania.json) ou du [puzzle VR](assets/vr.json). Produire le plan du projet à partir des données réelles disponibles. Garder les exemples intacts. Résoudre les chemins depuis ce dossier de skill et passer les fichiers du jeu par chemin absolu.

```sh
python scripts/audit.py PLAN.json --json
python scripts/playtests.py PLAN.json PARTIES.json --json
```

Utiliser Python 3.9+ ou refaire les calculs à la main. Exécuter la seconde commande seulement avec des relevés. Consulter le [protocole de test](references/playtest.md) et le [format d’exemple fictif](assets/runs.json). Pour les jeux sans fin unique, mesurer des parcours représentatifs et tester séparément les règles du mode.

Corriger en priorité les impossibilités de finir, raccourcis involontaires et reprises cassées. Traiter ensuite compression, rythme, orientation, difficulté, accessibilité et performances. Refaire le même parcours et un trajet voisin après chaque correction significative. Ne jamais déduire une qualité commerciale d’un calcul de distance ou d’un code de sortie.

## 5. Rendre un bilan vérifiable

Présenter le périmètre et les fichiers modifiés, puis un tableau cible / avant / après / source avec distance, temps direct, principal, exploration, attentes et concentration des objectifs. Indiquer les changements vécus par le joueur et les essais passés ou bloqués. Distinguer **mesuré en jeu**, **simulé**, **estimé** et **inconnu**. Si le moteur ne tourne pas ou si personne n’a découvert le niveau à l’aveugle, préciser exactement ce qui reste à éprouver.
