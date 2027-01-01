# Studio de parcours · Atlas 03

Partir d’une situation que le joueur peut réellement rencontrer. Quelle action disparaît si le joueur va droit au but ? Que lui reste-t-il s’il dépense sa dernière charge ? Où doit-il reprendre s’il échoue ? Le studio permet de répondre sur un plan et de préparer la vérification en jeu.

Dans le dossier du guide, lancer `python scripts/corpus.py --html atlas.html` avec un nom de sortie libre. Ouvrir le fichier puis **Studio de parcours**. Il fonctionne hors ligne. **Nouveau** crée un départ et une arrivée. **Insérer** ajoute une étape entre les deux. **Réglages** fixe les hypothèses du niveau. Le menu garde les plans de la session jusqu’à la fermeture de l’onglet. Exporter le plan pour le reprendre. Les scénarios sont fictifs et leurs durées sont des estimations de conception.

## Les vingt améliorations et leur vérification

| N° | Amélioration | Essai à faire |
| --- | --- | --- |
| 1 | Vingt études supplémentaires | Chercher un des jeux ci-dessous dans le [corpus](corpus.md). Distinguer une intention du studio, un retour critique et une hypothèse à vérifier. |
| 2 | Cinq problèmes supplémentaires | Choisir anticipation, revisite, extraction, conflit d’usages ou suspense. Lire les deux stratégies, puis le test qui les départage. |
| 3 | Passage de la référence à un prototype | Depuis une fiche, ouvrir **Essayer un parcours**. Choisir le modèle selon le genre ou la mécanique. L’analogie et les sources sont reprises dans la consigne. |
| 4 | Douze plans et un départ vierge | Comparer un espace 3D, une interaction fixe et un tour de cartes. Créer le plan du projet dans l’unité appropriée. |
| 5 | Carte déplaçable avec relief | Déplacer une étape, puis changer son altitude. Les longueurs automatiques suivent. Les parcours relevés conservent leur distance fixe. |
| 6 | Édition réversible | Modifier l’action, les durées, les objets ou le rôle d’une étape. Annuler puis rétablir. L’historique garde quarante modifications par plan. |
| 7 | Chemins à sens unique | Relier deux lieux, ajouter le retour ou couper un passage. Insérer une action conserve le coût et la condition sur le premier segment. |
| 8 | Objectifs et prérequis distincts | Marquer un objectif. Tester une sortie qui le contourne avant de conditionner un passage à sa visite. |
| 9 | Ressource limitée, gains uniques | Consommer une charge puis revenir au lieu de collecte. Le stock respecte le plafond et le gain ne réapparaît pas. |
| 10 | Partie pas à pas | Dans **Jouer**, suivre la route de son choix. Examiner le stock, les accès bloqués, le retour arrière et la reprise. |
| 11 | Impasses et faux choix | Rejouer depuis **Audit** le chemin qui épuise la réserve. Vérifier si la perte est voulue et signalée avant de la corriger. |
| 12 | Passages obligés et boucles | Repérer les étapes présentes dans toute victoire. Les détours imposant le retour au même état sont exclus des bifurcations qui font progresser. |
| 13 | Quatre lectures du trajet | Comparer le minimum de jeu actif normal et rapide, le minimum de temps écoulé et une éventuelle sortie prématurée. |
| 14 | Chronologie par étape | Déplier le déroulé. Isoler action, trajet et attente. Comparer les tours actifs aux tours calendaires dans la cité. |
| 15 | Coût de la reprise | Localiser le tronçon le plus long entre sauvegardes. Déplacer une reprise puis vérifier en jeu la restitution de l’inventaire et de l’objectif. |
| 16 | Objets et emplacements utiles | Dans la cale, rapprocher chaque caisse du poste qui s’en sert. Renseigner sa fonction et les places utilisables sans gêner le passage. |
| 17 | Pression simultanée | Étaler la relève de la jetée. Pour un jeu pacifique, compter les demandes concurrentes ou les gestes simultanés selon le contexte. |
| 18 | Comparaison A/B reproductible | Tester les trois variantes proposées. Contrôler les nouvelles alertes autant que les problèmes résolus et identifier les budgets modifiés. |
| 19 | Transfert à l’équipe | Exporter le plan réimportable, le schéma SVG, le rapport JSON contenant les deux plans et l’essai, ou la consigne contextualisée. |
| 20 | Vérification automatisée | Utiliser le même [moteur](../scripts/atlas_routes.js) dans le navigateur et dans les tests Node. Rejouer le chemin signalé avant de modifier la scène. |

## Quelles références consulter ?

Les 20 nouvelles études portent sur des situations précises. Sélectionner une piste puis vérifier si le contrôleur, la caméra, l’échelle et les règles de son jeu permettent de la transposer. Les 393 liens de la collection incluent 84 témoignages individuels. Ils ne mesurent pas une préférence générale des joueurs.

| Question de conception | Jeux à comparer |
| --- | --- |
| Comment faire lire un itinéraire avant l’engagement ? | Mirror’s Edge, DiRT Rally 2.0, The Legend of Zelda: Tears of the Kingdom, Pistol Whip |
| Qu’est-ce qui donne envie de réexaminer un lieu ? | Prey, Control, Batman: Arkham Asylum, Returnal |
| Comment ménager du suspense entre deux confrontations ? | Dead Space 2, The Long Dark, The Last of Us Part II, Dishonored |
| Quelle conséquence donner à l’ordre des décisions ? | FTL: Faster Than Light, Monster Train, Anno 1800, RimWorld |
| Qu’est-ce qui rend un détour ou une fin de trajet intéressant ? | Elden Ring, The Witness, Sea of Stars, Helldivers 2 |

## Choisir une échelle

| Plan dans [atlas-plans.json](../assets/atlas-plans.json) | Unité | Question à trancher |
| --- | --- | --- |
| `quai` · infiltration FPS | m | Un joueur rapide conserve-t-il un dernier choix avant la sortie ? |
| `canopee` · plateforme 2D | m | Le retour au même carrefour ouvre-t-il une possibilité avec la cloche ? |
| `cabine` · évasion VR | s | L’ordre des gestes reste-t-il possible depuis le poste fixe ? |
| `archives` · enquête | m | L’économie de pellicule à l’aller change-t-elle le trajet du retour ? |
| `course` · rallye | m | La route d’assistance contourne-t-elle le contrôle du col ? |
| `monde` · exploration | m | Les deux ordres de collecte permettent-ils de conclure ? |
| `plongee` · milieu sous-marin | m | La profondeur modifie-t-elle l’intérêt d’un raccourci ? |
| `convoi` · pilotage en équipe | m | La traction dépensée à l’aller manque-t-elle à la sortie ? |
| `cartes` · négociation | tour | Le coût de la première carte permet-il de signer le pacte ? |
| `cite` · construction | tour | Le chantier le plus économe en actions livre-t-il de l’eau le premier ? |
| `tactique` · extraction | tour | L’escouade peut-elle ramener le technicien après son engagement initial ? |
| `rythme` · séquence gestuelle | s | Les variations gardent-elles le même point de reprise musicale ? |

## Trois corrections à examiner

Dans **Comparer**, choisir **Essayer la variante proposée** sur un de ces trois exemples. Cette commande remplace B par un exemple éditorial, même si B a déjà été modifié. **Annuler** restaure le plan précédent. **Conserver B comme A** remplace la référence de comparaison. Exporter A auparavant pour la conserver au-delà de la session.

**Fonderie.** Le trajet normal dure 382,07 s de jeu actif. Avec la même géométrie à 6 m/s, le plus court tombe à 302,46 s pour 345 s visées. La variante demande de commuter l’alimentation sous la surveillance d’une sentinelle. Le treuil consomme une charge, le rail expose aux patrouilles. Les deux caisses excédentaires rejoignent les postes de travail. La pression maximale passe de quatre à trois, sans changer le nombre total d’objets. Le trajet rapide atteint 349,23 s. La plus longue reprise normale passe de 196,09 à 144,33 s. Tester séparément l’interaction, la circulation, la relève et la sauvegarde en jeu avant de retenir l’ensemble. Les 39 s de manipulation restent à chronométrer.

**Rallye.** La séquence `parc radio chrono` touche la ligne sans valider le col. La variante sépare la voie de service et préserve le choix tunnel ou gravier. Essayer de longer puis de heurter la glissière et vérifier le chronométrage après réapparition. La fermeture d’un lien ne prouve pas l’étanchéité des collisions.

**Cartes.** Après `main greffe faux`, le stock ne finance plus la signature. Réduire le coût de trois à une dose suffit pour finir en cinq tours, sous la cible de six. La variante introduit une contre-épreuve qui détermine quelle clause sera défendue ensuite. Elle restaure les six tours. Vérifier si cette décision change réellement la négociation suivante. Si les joueurs préfèrent la voie courte, réexaminer la cible.

## Utilisation par Codex, Claude Code ou dans les tests

Depuis le dossier du guide, avec Node 18 ou plus récent. Les redirections ci-dessous supposent une sortie UTF-8 et des noms libres. Sous Windows PowerShell 5, remplacer chaque redirection par `| Set-Content -Encoding utf8 nom.json` après avoir configuré la sortie de Node en UTF-8 pour le terminal.

```sh
node scripts/atlas_routes.js --liste
node scripts/atlas_routes.js --exemple cartes > a.json
node scripts/atlas_routes.js --variante cartes > b.json
node scripts/atlas_routes.js --analyser a.json
node scripts/atlas_routes.js --jouer a.json main greffe faux
node scripts/atlas_routes.js --comparer a.json b.json
node scripts/atlas_routes.js --controle b.json
node scripts/atlas_routes.js --consigne b.json
```

`--controle` retourne 0 sans alerte, 1 si le plan contient des alertes, 2 pour une donnée ou commande invalide. Les autres commandes renvoient 0 en cas de lecture réussie, même si l’analyse révèle une impasse. `--jouer` accepte une suite commençant au départ, même incomplète. Examiner `success`, `terminal`, `viable` et `choices`. Les résultats sont au format JSON sauf la consigne en texte. Le rapport comparatif et la sélection de références ne sont pas des plans importables.

## Lire les calculs sans surestimer leur portée

- **Géométrie.** Les deux axes du schéma vont de 0 à 100. En mètres, multiplier les écarts horizontaux par `scale` et utiliser `z` directement en mètres. Le dessin rectangulaire est schématique. Une longueur fixe positive prime sur la distance directe. Une alerte signale un relevé plus court que la ligne droite. En secondes ou en tours, les distances restent nulles. En tours, l’attente et les actions sont entières.
- **Temps.** `work` désigne le temps actif supplémentaire au déplacement. Éviter de compter deux fois une action accomplie en roulant. Chaque passage répète l’action et l’attente. Seule la vitesse de déplacement change pour la route rapide. Le trajet écoulé minimise l’activité plus les attentes à allure normale. Le graphe peut donner des parcours distincts pour ces trois minimums.
- **État.** Un lieu, les objectifs, prérequis et gains déjà visités et une réserve entière définissent un état. Débiter le coût avant l’entrée, puis créditer le gain une seule fois dans la limite de capacité. Les surplus sont perdus. L’arrivée est terminale, même en cas d’objectif manquant. Le moteur explore les états accessibles puis remonte depuis les sorties gagnantes pour détecter les choix sans issue.
- **Branches.** Un embranchement compte si deux options peuvent aboutir sans revenir exactement au même état de départ. Le rapport distingue les lieux et le nombre d’états concernés. Deux routes peuvent encore se rejoindre rapidement. Vérifier que les conséquences vécues diffèrent. Les alertes d’impasse donnent un témoin par liaison, les faux choix un premier exemple.
- **Reprise.** La sauvegarde suit l’action de l’étape. La mesure additionne déplacement et activité jusqu’au prochain point inclus sur la route normale. Les attentes sont séparées. Elle ne contient ni chargement ni temps de récupération après l’échec. Le bouton de reprise reconstitue la séquence depuis son origine.
- **Limites.** Chaque fichier de plan est limité à 1 Mo, 2 à 24 étapes, 96 passages, 6 références, 100 unités de réserve, 12 000 états et 90 000 transitions. Le rejeu accepte jusqu’à 12 001 étapes. Scinder une grande carte par région ou mission, transmettre le stock d’entrée et les conditions de retour, puis vérifier les raccords dans le jeu. Le modèle reste déterministe, avec une seule réserve et un prérequis par liaison.
- **Validation.** Les places utiles, pressions simultanées et durées sont déclarées. Une alerte corrigée ne démontre ni l’équilibre, ni la lisibilité, ni le plaisir. Confronter la scène jouée, les collisions, les lignes de vue et les temps réels au [protocole de test](playtest.md). Relire les données importées et les consignes avant usage. L’atlas ne téléverse aucun plan.
