# Level Design Master

Un skill en français pour **Codex, Claude Code et les agents qui lisent SKILL.md**. Il aide à transformer une petite scène de démonstration en niveau complet. L’agent part du temps que le joueur doit passer à jouer, mesure ses déplacements et répartit les décisions dans l’espace.

> **« Agrandis ce niveau »** doit conduire l’agent à ouvrir la scène utilisée par le jeu, suivre le trajet le plus court, construire le parcours entier en volumes simples, essayer ses embranchements et vérifier le résultat.

[Instructions du skill](.agents/skills/level-design-master/SKILL.md) · [Fiche de niveau](.agents/skills/level-design-master/assets/brief.md) · [Protocole de test](.agents/skills/level-design-master/references/playtest.md)

## Étudier des jeux de référence

L’[atlas du level design](.agents/skills/level-design-master/references/corpus.md) confronte **165 jeux** dans **21 familles** autour de **30 problèmes de conception**. Les [fiches sourcées](.agents/skills/level-design-master/assets/corpus.json) distinguent observation, interprétation, composition visuelle, adaptation, essai et risque. Chaque fiche comporte au moins deux liens, dont un retour de presse ou de joueur. Les 393 liens comprennent 84 avis individuels.

Le [studio de parcours et ses 20 améliorations](.agents/skills/level-design-master/references/studio-parcours.md) permet de dessiner un niveau ou une séquence de tours, puis de jouer chaque embranchement. Il fournit **12 plans modifiables** et **3 variantes**. Dans le fichier HTML, choisir **Studio de parcours → Comparer → Essayer la variante proposée** sur le plan FPS. Les deux parcours utilisent les mêmes vitesses et la même cible.

La [deuxième édition et ses 20 améliorations](.agents/skills/level-design-master/references/atelier-atlas.md) relie les exemples à **12 mesures avant/après**. Ouvrir l’atelier pour comparer la durée utile, le chevauchement des attaques ou le nombre de caisses par poste, puis produire une consigne fondée sur les valeurs du projet.

Depuis `.agents/skills/level-design-master`, utiliser Python 3.9 ou plus récent, sans paquet supplémentaire.

```sh
python scripts/corpus.py --html atlas.html
python scripts/corpus.py --probleme duree --limite 2
python scripts/corpus.py --famille cartes --probleme choix --json
python scripts/corpus.py --croiser cartes tirs --probleme choix
```

Ouvrir le fichier créé hors ligne. Choisir un problème pour lire une comparaison guidée, ou rapprocher librement deux fiches avec **Comparer avec…**. Le bouton **Préparer une consigne** propose un essai à mener dans le projet. Le jeu ne dépend d’aucun service de l’atlas.

## Jouer une traversée complète et mesurer sa durée

Depuis `.agents/skills/level-design-master`, avec Python 3.9 ou plus récent, créer les deux fichiers ci-dessous.

```sh
python scripts/voyage.py assets/traversee.json --html traversee.html
python scripts/review.py assets/review-routes.json --html controles.html
```

Ouvrir **traversee.html** dans un navigateur. Les quatre formats enchaînent de 6 à 20 escales avec des manœuvres, des sauvetages facultatifs, des raccourcis, des interventions et une reprise locale. Le **Banc d’essai** exporte les deux profils automatiques par format. Le jeu enregistre séparément le relevé de l’auteur.

Sur l’objectif de 20 minutes, le pilotage automatique achevait la maquette en 9 min 36 s à vitesse de croisière. L’ajout d’opérations en mer porte ce trajet à 20 min 13 s. Le profil rapide termine la nouvelle version en 11 min 09 s. Ces essais de simulation ne remplacent pas des premières parties humaines.

[Reproduire la comparaison](.agents/skills/level-design-master/references/essais.md) · [Jouer et adapter le parcours](.agents/skills/level-design-master/references/traversee.md) · [Relire les journaux](.agents/skills/level-design-master/references/journal.md)

Le rapport **controles.html** présente trois contrôles indépendants applicables à d’autres genres. Ils repèrent les secteurs contournés grâce aux capacités de déplacement, les ennemis et décors visibles simultanément, les attentes comptées deux fois et les choix équivalents dans les jeux de cartes ou de gestion.

## Composer une mission et en jouer des extraits

Depuis `.agents/skills/level-design-master`, utiliser Python 3.9 ou plus récent. La première commande crée un nouveau dossier à ouvrir par `index.html`. La seconde produit une synthèse imprimable. Les deux fonctionnent sans réseau ni dépendance additionnelle.

```sh
python scripts/studio.py assets/studio.json essai-estuaire
python scripts/review.py assets/review-estuary.json --html revue-estuaire.html
```

Dans **Mission**, comparer les propositions de 20, 45, 60 et 90 minutes, leurs détours et leur trajet rapide. **Jouer** permet de parcourir les 14 salles de l’écluse. **Crise** propose deux évacuations après une rupture. **Personnel** montre la rencontre et l’évacuation de quatre personnages. **Étages 3D** vérifie les gabarits et l’effet d’une panne. **Parcours** compare la signalétique avant et après correction. **Outils** prépare les échanges applicables au jeu.

Ces maquettes indépendantes servent à éprouver des décisions de conception. Les quatre durées sont des estimations pour une mission à construire. Les deux fichiers OBJ sont des volumes de travail en mètres. Pour adapter les données et le protocole à un vrai jeu, consulter [l’atelier](.agents/skills/level-design-master/references/estuaire.md), [le correcteur](.agents/skills/level-design-master/references/directeur.md) et [les outils complémentaires](.agents/skills/level-design-master/references/partenaires.md).

## Générer une maquette jouable

Depuis `.agents/skills/level-design-master` avec Python 3.9 ou plus récent, lancer les commandes suivantes. Le dossier de sortie doit être neuf.

```sh
python scripts/blockout.py assets/blockout.json
python scripts/export_blockout.py assets/blockout.json essai-port
python scripts/review.py assets/review-layout.json --html controle-port.html
```

Ouvrir `essai-port/play.html` pour parcourir [Écluse 07](.agents/skills/level-design-master/assets/blockout.json). La maquette assemble 14 salles, 66 objets et 6 gardes. Trois commandes modifient les portes. Le trajet court fait 206 pas dont 14 exposés. Huit pas supplémentaires permettent de traverser sans entrer dans les champs de vision modélisés. En fermant la liaison directe vers l’estacade, la voie de secours passe à 232 pas.

Le [guide de la maquette](.agents/skills/level-design-master/references/maquette.md) explique comment remplacer les paramètres par ceux du projet. Le dossier exporté contient aussi le tracé SVG, le plan JSON, les volumes JSON et une scène OBJ importable. Ces résultats testent un secteur en vue de dessus avant sa reprise dans le moteur.

Pour produire une scène éditable avec vérification des dimensions et collections par rôle, suivre le [guide Blender 5](.agents/skills/level-design-master/references/geometrie.md). La génération des autres formats fonctionne avec Python seul.

## Choisir selon les actions du joueur

| Famille | Questions de conception |
| --- | --- |
| [FPS, TPS, 2D, 2.5D, 3D, VR, course, monde ouvert et arènes](.agents/skills/level-design-master/references/genres.md) | Où peut-on aller, à quelle vitesse, avec quelle visibilité et quel choix de trajet ? |
| [Builder, gestion, stratégie, survie, cartes, plateau et RPG](.agents/skills/level-design-master/references/systemes.md) | Quels emplacements et ressources permettent de progresser, de contrer ou de récupérer une erreur ? |
| [Rythme, arcade, hordes, boss, puzzles, récit et mini-jeux](.agents/skills/level-design-master/references/arcade.md) | Quel signal perçoit-on, quand faut-il réagir et combien de menaces faut-il traiter à la fois ? |
| [GPS, AR, vol, changement d’époque, foule, collection, pêche et hybrides](.agents/skills/level-design-master/references/hybrides.md) | Quelles règles et propriétés persistent lorsque la situation change ? |

L’[audit de population](.agents/skills/level-design-master/references/population.md) contrôle les fourchettes de quantités, emprises, voisinages, conflits, itinéraires et pics d’ennemis déclarés. Le [test économique](.agents/skills/level-design-master/references/economie.md) rejoue les choix d’une partie de cartes ou d’un chantier. Les quantités dépendent des usages, des contraintes et des tests du projet.

## Mon niveau se termine en quelques secondes

Faire jouer la voie directe dès la première prise de contrôle. Tester une commande répétée en restant sur place, les changements d’état et les chemins qui sautent une étape. Chronométrer ensuite des premières parties indépendantes. La [revue des essais](.agents/skills/level-design-master/references/terrain.md) propose dix contrôles pour choisir une correction adaptée au jeu et mesurer son effet.

Depuis `.agents/skills/level-design-master`, essayer ces deux commandes. La première détecte la sortie d’une station de pompage en trois pressions sur un seul bouton et renvoie 1. La seconde produit le [rapport de neuf exemples](.agents/skills/level-design-master/assets/review-field.json) et renvoie 0.

```sh
python scripts/sessions.py assets/sessions-short.json
python scripts/review.py assets/review-field.json --html terrain.html
```

Le [relevé JavaScript](.agents/skills/level-design-master/scripts/session.mjs) peut être branché sur les actions acceptées par le moteur pendant les essais. Les autres moteurs peuvent exporter le [même format](.agents/skills/level-design-master/references/sessions.md). Garder séparés robots, concepteurs et nouveaux joueurs.

## Préparer puis vérifier une mission

1. **Avant de tracer**, [dimensionner le parcours](.agents/skills/level-design-master/references/dimensionnement.md) par phases. Dans l’exemple du delta, une mission de 20 à 25 minutes avec une coupe en vedette et une écluse de 120 m conduit à prévoir de 3 684 à 4 476 m cumulés. Ces bornes dépendent des vitesses et du contenu de cette mission.
2. **Pendant la construction**, comparer la route rapide et le parcours prévu. L’audit signale les tronçons répétés sans nouvelle progression et retire leur contribution pour tester les durées et distances minimales. [La grille](.agents/skills/level-design-master/references/grille.md) localise les contournements et vérifie les passages avec le gabarit et le mobilier.
3. **Pendant les essais**, confronter le plan aux [événements du jeu](.agents/skills/level-design-master/references/traces.md). Repérer la liaison inconnue, la reprise qui oublie un objectif ou le temps perdu après un échec.
4. **Après correction**, relancer la [revue de projet](.agents/skills/level-design-master/references/revue.md) avec les mêmes cibles. Elle rassemble les écarts, propose un premier test et produit un rapport HTML autonome ou un résultat JSON pour les tests automatisés.

| Si le problème concerne… | Contrôle à lancer |
| --- | --- |
| Des ennemis qui attaquent ensemble | [Rencontres](.agents/skills/level-design-master/references/rencontres.md) pour croiser accès aux réponses, énergie, survivants, temps de réaction et récupération |
| Une piste trop courte ou un virage illisible | [Course](.agents/skills/level-design-master/references/course.md) pour simuler un tour lancé, vérifier le freinage et localiser les fenêtres de dépassement |
| Une partie de cartes ou un chantier qui se bloque | [Choix](.agents/skills/level-design-master/references/choix.md) pour explorer les suites possibles, rejouer l’impasse et distinguer victoire possible et stratégie garantie |

## Vérifier si tout est concentré autour du départ

| Échelle | Contrôle | Décision à prendre |
| --- | --- | --- |
| Poste de jeu | [Visibilité et accès en 2D et 3D](.agents/skills/level-design-master/references/visibilite.md) | Distinguer une destination visible au loin d’une commande déjà activable. Vérifier la première exposition au danger. |
| Zone | [Carte des temps d’accès](.agents/skills/level-design-master/references/couverture.md) | Comparer les endroits bien et mal desservis, déplacer un objet existant et mesurer le coût local du changement. |
| Région | [Monde ouvert](.agents/skills/level-design-master/references/monde.md) | Examiner les intervalles entre les activités, les refuges, les liaisons sans retour et les solutions de rechange. |
| Séquence | [Approvisionnement](.agents/skills/level-design-master/references/ressources.md) | Déterminer le minimum de prises à placer avant chaque dépense selon les réserves et les capacités disponibles. |

Le [module d’export JavaScript](.agents/skills/level-design-master/assets/sample-ground.mjs) peut interroger la fonction de collision du projet sur une scène de test figée. Pour comparer deux implantations, lancer depuis le dossier du skill la commande suivante.

```sh
python scripts/compare_coverage.py assets/coverage-before.json assets/coverage.json --group Ravitaillement --html acces.html
```

Le rapport interactif fonctionne hors connexion. Changer le délai, comparer un point sur les deux cartes et vérifier les emplacements qui perdent du temps. Le déplacement des réserves du dépôt fictif fait passer la couverture à deux secondes de 43 à 47 positions sur 71 en conservant les trois réserves.

> $level-design-master Repère ce que je peux déjà voir et utiliser depuis le départ. Cartographie les temps vers le ravitaillement avec les collisions réelles. Compare deux répartitions à quantité égale puis teste le trajet sans le butin optionnel. Conserve les temps de respiration voulus, corrige les blocages et reteste le secteur qui perd le plus.

## Agrandir un niveau puis vérifier ce que le jeu charge

Sur le prototype fictif des îlots, [le lot de production](.agents/skills/level-design-master/assets/review-production.json) compare douze combinaisons de séquences jouables. Le plan proposé passe de **2 min 10 à 11 min 10** en découverte. La voie directe prend **5 min**. La cible de ce scénario correspond à une courte mission. Les durées et les coûts restent des hypothèses jusqu’à la réalisation et aux essais.

Depuis `.agents/skills/level-design-master`, utiliser Python 3.9 ou plus récent. La première commande produit un rapport hors ligne. La deuxième crée un nouveau plan uniquement si une proposition respecte les contraintes et le budget. La troisième le vérifie à nouveau.

```sh
python scripts/review.py assets/review-production.json --html production.html
python scripts/export_plan.py assets/extensions.json proposition.json
python scripts/audit.py proposition.json
```

| Contrôle | Application |
|---|---|
| [Agrandissement](.agents/skills/level-design-master/references/extensions.md) | Insérer des séquences jouables en préservant les raccourcis et les cibles de durée. |
| [Espace parcouru](.agents/skills/level-design-master/references/empreinte.md) | Distinguer terrain nouveau et retours dans les mêmes cellules en 2D et 3D. |
| [Scène chargée](.agents/skills/level-design-master/references/scene.md) | Comparer repères, échelle, accessoires et populations actives à un instantané du moteur. |
| [Campagne](.agents/skills/level-design-master/references/campagne.md) | Estimer la durée des branches compatibles et repérer les prérequis impossibles. |
| [Abris](.agents/skills/level-design-master/references/abris.md) | Comparer le trajet le plus court et l’exposition continue entre deux abris. |
| [Patrouilles](.agents/skills/level-design-master/references/patrouilles.md) | Mesurer le créneau de passage entre les rondes et la marge d’erreur. |
| [Chargement du monde](.agents/skills/level-design-master/references/chargement.md) | Anticiper les cellules à charger à pleine vitesse et chiffrer le pic mémoire. |
| [Portes de course](.agents/skills/level-design-master/references/portes.md) | Vérifier l’ordre des portes, le sens et les raccourcis sur un tour enregistré. |
| [Parcelles](.agents/skills/level-design-master/references/parcelles.md) | Tester les empreintes des bâtiments, les accès et la place pour une extension. |
| [Tours de cartes](.agents/skills/level-design-master/references/tours.md) | Distinguer les cartes abordables des actions légales et vérifier une suite de tours. |

La [méthode de production](.agents/skills/level-design-master/references/production.md) explique comment passer du plan au moteur. L’[adaptateur JavaScript](.agents/skills/level-design-master/scripts/capture.mjs) aide à relever les positions et les quantités réelles. En C#, GDScript ou C++, exporter le même format JSON. Le rapport recoupe les mesures et indique où intervenir. Les données d’exemple sont synthétiques.

## Dix contrôles à choisir selon le problème

| Mesure | Utilité |
|---|---|
| [Rythme](.agents/skills/level-design-master/references/rythme.md) | Repérer les longues pauses entre décisions, les actions répétées et le retour trop rapide d’un pic de pression. |
| [Reprises](.agents/skills/level-design-master/references/reprises.md) | Calculer où reprendre, combien de temps on rejoue et quels états ont changé au chargement. |
| [Génération](.agents/skills/level-design-master/references/graines.md) | Comparer des graines rejouées à profil constant et retrouver celle qui bloque, se répète ou dépasse le budget. |
| [Main de départ](.agents/skills/level-design-master/references/ouvertures.md) | Comparer les chances de réunir une combinaison au tirage, après correction et après les pioches. |
| [Sauts](.agents/skills/level-design-master/references/sauts.md) | Mesurer le temps laissé pour sauter en tenant compte des obstacles et de la réception. |
| [Déplacement 3D](.agents/skills/level-design-master/references/gabarits.md) | Vérifier gabarit, paliers, postures et pente dans les deux sens. |
| [Placement](.agents/skills/level-design-master/references/implantation.md) | Répartir accessoires, PNJ et ennemis sur des supports compatibles en préservant les passages. |
| [Départs multijoueurs](.agents/skills/level-design-master/references/departs.md) | Comparer les temps d’accès, les sorties indépendantes et la première menace pour chaque profil. |
| [Extraction](.agents/skills/level-design-master/references/extraction.md) | Attribuer les places et vérifier le temps de maintien continu malgré les interruptions. |
| [Logistique](.agents/skills/level-design-master/references/logistique.md) | Mesurer le premier lot, le débit et les retards de transport avant l’échéance. |

Depuis `.agents/skills/level-design-master`, lancer `python scripts/review.py assets/review-ten.json --html revue-dix.html`. Le [manifeste](.agents/skills/level-design-master/assets/review-ten.json) réunit dix exemples fictifs. Chaque contrôle fonctionne aussi séparément avec `python scripts/NOM.py assets/NOM.json --json`. Le rapport permet de repérer une décision trop tardive, un passage bloqué ou une sortie sans place, puis de revenir aux paramètres de la scène.

Sur le port, la voie principale dure 24 minutes actives. Une action plus rapide peut ramener cette durée sous la cible. Quand le contenu paraît court, mesurer la voie directe et la progression d’un nouveau joueur. Enrichir les approches et les conséquences de chaque secteur avant d’augmenter les distances. Ne compter ni les échecs répétés ni les files d’attente comme contenu supplémentaire.

### Générer le rapport de démonstration

Depuis la racine du dépôt, avec Python 3.9 ou plus récent, lancer les commandes ci-dessous. Le premier fichier contient neuf cas fictifs. Le second reproduit volontairement un port condensé, un chantier sans recours et des pénuries. La dernière commande doit donc renvoyer le code 1.

```sh
cd .agents/skills/level-design-master
python scripts/review.py assets/review.json --html revue-demo.html
python scripts/review.py assets/review-failure.json --json
```

Pour son jeu, copier le [manifeste](.agents/skills/level-design-master/assets/review.json) dans le projet, choisir `project`, garder les contrôles utiles et remplacer les données fictives par les exports correspondants. On peut définir une baisse de durée tolérée et un nombre minimal d’essais de découverte. Le rapport sépare les modèles, les tentatives synthétiques et les parties déclarées en jeu.

## Mettre à jour tous les projets liés

Modifier le [dossier canonique](.agents/skills/level-design-master/) puis publier la révision sur `main` après validation. Chaque jeu lié contient seulement [ce point d’entrée](distribution/level-design-master/SKILL.md) dans chacun des deux dossiers d’agents. La prochaine tâche qui active le skill demande à l’agent de résoudre `main` et de lire le guide et ses ressources à la même révision. Demander le SHA lu pour vérifier quelle version il utilise.

Cette liaison fonctionne quand l’agent accède à GitHub ou à Git et suit les instructions. Elle n’installe aucun service dans le jeu. Hors ligne, une copie connue ou les consignes minimales du renvoi restent utilisables. Conserver le nom du dépôt, la branche et le chemin du guide pour éviter de remplacer les renvois. Le texte de déclenchement local reste fixe, les évolutions de méthode et d’outils se font au centre.

## Essayer sur un projet

Depuis une copie de ce dépôt, indiquer le chemin d’un projet existant. Python 3.9 ou plus récent suffit, sans paquet supplémentaire. Sous Windows, `py -3` peut remplacer `python`.

```sh
python install.py "../mon-jeu" --dry-run
python install.py "../mon-jeu"
```

Par défaut, l’installateur pose les deux renvois. Ajouter `--agent codex` ou `--agent claude` pour limiter l’installation. Le mode `--mode snapshot` réserve une copie complète et fixe aux postes sans réseau. Si une installation différente existe, comparer les adaptations avant toute migration. L’installateur refuse de l’écraser.

| Agent | Emplacement dans le jeu | Invocation explicite |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/level-design-master/` | `$level-design-master` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/level-design-master/` | `/level-design-master` |
| Autre agent | Installer le [renvoi](distribution/level-design-master/) dans le répertoire de skills ou lui indiquer le fichier à lire | « Lis SKILL.md puis applique-le au niveau chargé par le jeu. » |

L’activation implicite dépend de la configuration de l’agent. Un éventuel skill `level-design` déjà présent dans le jeu est conservé.

## Demandes prêtes à utiliser

> $level-design-master Avant de produire le décor, dimensionne ma mission selon les vitesses du jeu, le budget d’actions et les raccourcis. Construis toutes ses étapes, teste la traversée rapide et montre les passages répétés sans changement. Compare la version précédente et la nouvelle dans une revue HTML avec les hypothèses restant à chronométrer.

> $level-design-master Évalue les accessoires, les PNJ, les couverts, les ressources et les ennemis secteur par secteur. Justifie les quantités, simule la deuxième vague si la première survit, adapte les placements au lieu et rejoue les accès et les replis.

> /level-design-master Vérifie une ouverture normale et une mauvaise ouverture de mon builder ou de mon TCG. Explique les actions qui restent possibles, corrige les blocages involontaires et compare la simulation à une partie réelle si elle est disponible.

**Refondre une mission existante dans Codex**

> $level-design-master Ouvre la mission jouée depuis le menu. Tout est condensé autour du départ. Mesure la route rapide et le temps de jeu principal. Recompose la carte pour 25 à 35 minutes de découverte avec un trajet alternatif risqué et un retour qui change la situation. Implémente le parcours complet, teste la sauvegarde et compare avant et après. Conserve la vitesse du joueur.

**Élargir une région 2D dans Claude Code**

> /level-design-master Reprends cette région du metroidvania. Mesure les trajets en tuiles avec et sans dash. Montre un passage inaccessible, apprends la capacité dans un espace sûr, puis ouvre un retour qui transforme l’ancienne salle. Teste les chutes et les reprises des deux côtés.

Le [plan fictif du Carillon noyé](.agents/skills/level-design-master/assets/metroidvania.json) illustre ce cas. Le puits change d’état au retour. Une voie haute privilégie la maîtrise du dash, tandis que les bassins proposent une progression par manipulation.

**Préserver un lieu compact**

> Applique Level Design Master à ce puzzle VR assis. Garde le joueur au même endroit. Vérifie la portée des mains, la lisibilité des indices, la récupération après erreur et le temps nécessaire quand on connaît la solution.

## Exemple de diagnostic

Dans [Les vannes du port](.agents/skills/level-design-master/references/port.md), les trois commandes sont dans le même hangar et un accès direct au bac permet de les ignorer. La refonte donne un rôle à la rive, aux silos, à l’écluse et à la tour. Elle conserve une voie rapide par les toits. Les chiffres ci-dessous viennent de deux **plans fictifs**, sans chronométrage en moteur.

| Indicateur | Prototype | Refonte |
| --- | ---: | ---: |
| Parcours principal | 120 m | 1 440 m |
| Durée active principale | 3 min | 24 min |
| Fin la plus rapide | 10 s | 9 min 55 s |
| Objectifs obligatoires dans la même zone, au maximum | 3 | 1 |
| Temps passif principal | 60 s | 8 s |

Si les actions de la refonte prennent deux fois moins de temps, le parcours principal tombe à **16 minutes**. L’agent doit donc vérifier les durées des interactions en jeu. Les objectifs de cette mission sont ajustables. Le [puzzle VR](.agents/skills/level-design-master/assets/vr.json) peut, lui, tenir en quatre minutes à zéro mètre de déplacement.

## Reproduire les contrôles

Lancer les tests à la racine du dépôt. Les commandes suivantes utilisent ensuite les données d’exemple depuis le dossier du skill.

```sh
python -m unittest discover -s tests -v
cd .agents/skills/level-design-master
python scripts/audit.py assets/after.json
python scripts/audit.py assets/metroidvania.json
python scripts/audit.py assets/vr.json
python scripts/population.py assets/population.json
python scripts/economy.py assets/builder.json
python scripts/economy.py assets/cards.json
python scripts/playtests.py assets/after.json assets/runs.json
python scripts/scope.py assets/scope.json
python scripts/grid.py assets/grid.json
python scripts/sightlines.py assets/sightlines.json
python scripts/world.py assets/world.json
python scripts/coverage_map.py assets/coverage.json
python scripts/supplies.py assets/supplies-after.json
python scripts/encounters.py assets/encounters.json
python scripts/racing.py assets/racing.json
python scripts/choices.py assets/choices.json
python scripts/traces.py assets/after.json assets/traces.json
python scripts/review.py assets/review.json --json
python scripts/review.py assets/review-ten.json --json
python scripts/review.py assets/review-production.json --json
python scripts/review.py assets/review-field.json --json
python scripts/review.py assets/review-layout.json --json
```

Pour observer un échec attendu, lancer `python scripts/audit.py assets/before.json`. Le code de sortie est 1. Ajouter `--json` aux commandes d’analyse pour obtenir le détail par segment ou par profil.

- [Audit du plan](.agents/skills/level-design-master/references/audit.md) — vérifier distances praticables, concentration, temps actifs, attentes, chemins, prérequis, sorties prématurées et blocages. Le résultat dépend du graphe fourni.
- [Analyse des parties](.agents/skills/level-design-master/references/playtest.md) — comparer des relevés distincts de découverte, traversée directe et exploration. Isoler les abandons, reprises et détours. Le fichier fourni contient des données de démonstration.

Le skill guide l’agent dans l’éditeur ou le code du jeu. Les outils Python examinent des données exportées ou décrites. La qualité finale demande une vérification des collisions, de l’orientation, des rencontres, du rythme et des performances dans le jeu.
