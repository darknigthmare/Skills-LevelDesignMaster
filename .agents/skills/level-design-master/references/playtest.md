# Tester le niveau du départ à la sortie

## Préparer une mesure reproductible

- Fixer la version, la carte, la graine éventuelle, le matériel, le mode, la difficulté, les capacités et l’état initial. Reprendre les objectifs de durée et les budgets du projet.
- Tester d’abord la géométrie jouable avec les vitesses, collisions, interactions et caméras du jeu. Rejouer après intégration du décor, de l’éclairage, du son et du chargement des zones.
- Utiliser les traces locales du projet ou un relevé manuel horodaté. Consigner, par tentative, le temps écoulé, la zone, la position, l’événement, l’objectif actif et les capacités acquises. Vérifier le départ et la fin du chronomètre sur une capture.
- Marquer les entrées et sorties de zone, embranchements, premiers contacts, changements d’objectif, déblocages, morts, reprises et fin effective. Enregistrer aussi les tentatives abandonnées et leur dernière action.
- Isoler pauses, chargements, cinématiques, attentes imposées et portions rejouées après échec. Conserver le temps total ressenti. Pour le temps actif, compter une seule fois les activités simultanées, comme courir en combattant.

## Effectuer des passages distincts

| Passage | Manipulation | Indices à relever |
| --- | --- | --- |
| Découverte | Observer une personne qui ignore la solution, avec les aides par défaut, sans lui indiquer la route. | Première destination perçue, hésitations, fausses pistes, zones oubliées, moments de surprise. |
| Direct | Repartir d’une sauvegarde vierge, utiliser les mouvements rapides autorisés, ignorer le facultatif. | Temps jusqu’au premier choix, actions obligatoires, raccourcis et conditions de victoire réellement vérifiées. |
| Exploration | Suivre chaque détour, revenir après un déblocage puis rejoindre la route principale. | Gain, coût du retour, changement du lieu et compréhension du prochain but. |
| Rupture | Inverser les objectifs, quitter un combat, épuiser une ressource, mourir pendant une transition, recharger. | Blocage, doublon de récompense, sortie prématurée, retour dangereux ou progression perdue. |

Nommer une simulation ou un parcours d’auteur comme tel. Laisser la découverte humaine à vérifier si personne de nouveau n’a joué. Garder les résultats par profil, indiquer l’effectif et les écarts. Examiner chaque échec avant de synthétiser les réussites.

## Corriger la cause dans le niveau

| Observation | Vérification puis modification à essayer |
| --- | --- |
| Tous les objectifs se règlent depuis l’entrée | Tracer les vues, portées et volumes d’activation. Garder une vue sur la destination, déplacer une action derrière une décision tactique puis tester le contournement. |
| La durée repose sur un seul combat | Chronométrer l’approche et la sortie sans ennemis dans une copie de test. Redistribuer la pression entre reconnaissance, manœuvre et conséquence jouable. |
| Long trajet sans décision | Relever la dernière information utile. Raccourcir la portion vide ou donner au joueur un choix lisible entre risque, ressource et position. Préserver les respirations intentionnelles. |
| Une boucle ressemble à une erreur de parcours | Revoir la vue depuis chaque sens d’arrivée. Montrer le raccourci avant son ouverture, puis rendre son nouvel état perceptible. |
| Durée élevée due aux reprises | Refaire le trajet depuis le point de contrôle. Déplacer la reprise après la partie maîtrisée et vérifier les ressources disponibles pour la suite. |

Modifier une cause à la fois. Rejouer à conditions comparables et joindre un avant/après localisé. Pour une nouvelle mesure de découverte, changer de testeur. Contrôler aussi les itinéraires voisins.

## Vérifier avant livraison

- **Orientation et accessibilité.** À chaque bifurcation, vérifier le repère depuis la caméra réelle. Tester sans son et sans distinction des couleurs. Prévoir des indices redondants, des commandes accessibles et une solution de repli quand une interaction minutée bloque la progression.
- **Rencontres et IA.** Vérifier les lignes de vue, l’annonce des dangers et la possibilité de réagir. Faire poursuivre puis décrocher les agents aux portes, escaliers et limites de zone. Tester les alliés dans les passages étroits et la fin d’une vague si un ennemi reste coincé.
- **Persistance.** Sauvegarder avant et après chaque changement irréversible. Relancer le jeu, vérifier portes, objets, objectifs, ennemis et compagnons, puis finir depuis la reprise. En coopération, tester aussi un joueur en retard et la reconnexion.
- **Performances.** Traverser à vitesse maximale dans les deux sens, à froid puis à chaud. Profiler la vue la plus chargée et le pic de combat sur la cible disponible. Comparer temps de trame, saccades, mémoire et retards de collision aux budgets du projet. Retester après optimisation.

## Si le moteur ne démarre pas

Inspecter les scènes, unités, volumes, scripts et données de navigation disponibles. Dérouler les transitions sur papier ou par test de données, en suivant lieu, clés, capacités et objectifs. Chercher une clé derrière sa propre porte, un saut à sens unique sans sortie ou une reprise incohérente. Décrire comment reproduire chaque anomalie.

Séparer dans le bilan les observations en jeu, résultats statiques, estimations et vérifications restantes. Indiquer le chemin de la scène, l’état de départ, les actions et le résultat attendu pour chaque essai manquant. Laisser collisions réelles, lisibilité, durée vécue et performances en attente de vérification.

## Comparer les relevés

Exécuter `python scripts/playtests.py plan.json runs.json [--json]` depuis le dossier du skill avec les chemins réels. Utiliser Python 3.9 ou plus récent. Copier le fichier fictif `assets/runs.json` dans le projet et y remplacer toutes les lignes par les relevés d’une même version et de conditions comparables.

Fournir une liste JSON, avec un objet par tentative. Renseigner les champs suivants.

| Champ | Valeurs |
| --- | --- |
| `id` | Identifiant texte unique de tentative |
| `profile` | `discovery` (découverte), `direct` ou `exploration` |
| `source` | `new_player` (personne ignorant la solution), `author` ou `bot` |
| `outcome` | `completed` ou `abandoned` |
| `elapsed_s` | Temps écoulé total, égal à la somme ci-dessous à 1 ms près |
| `nonplay_s`, `replay_s`, `optional_s`, `main_s` | Affecter chaque instant à la première catégorie applicable dans cet ordre. Séparer le non-jeu, les reprises après échec, les détours facultatifs et le jeu principal. |

Utiliser des secondes numériques finies et positives ou nulles. Vérifier la répartition sur la trace, car une somme juste ne garantit pas la qualité du classement. Lire les médianes des réussites par profil et source. Compter les abandons à part. Comparer **chaque réussite** sur `main_s` aux bornes inclusives de `targets`, de `main_min_s` à `main_max_s` en découverte et au moins `rush_min_s` en direct. L’exploration reste descriptive.

Interpréter 0 comme l’absence d’écart observé, 1 comme un écart ou aucune réussite et 2 comme une erreur d’entrée. Vérifier la couverture des profils et `new_player_discoveries` séparément. Un code 0 peut reposer uniquement sur un bot ou un parcours exploratoire.
