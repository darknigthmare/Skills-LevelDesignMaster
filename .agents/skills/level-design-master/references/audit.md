# Décrire un parcours vérifiable

Travailler sur un plan par version, mode, point de départ et difficulté. Construire ce JSON dans le projet à partir des scènes, splines, tuiles, trajets de navigation ou relevés disponibles. Associer les identifiants aux objets du jeu dans les notes du projet. Si les nombres viennent d’une proposition, étiqueter le résultat comme prévision. Le script ne lit pas le moteur.

## Format JSON

Prendre `assets/after.json` pour une mission à embranchements et `assets/vr.json` pour un puzzle. Les temps sont en secondes. Les noms de champs sont stricts.

| Champ | Comment le renseigner |
| --- | --- |
| `name`, `unit` | Titre et unité de longueur commune, par exemple m, tuile, pixel. |
| `speed`, `rush_speed` | Vitesses effectives positives, en unités par seconde de déplacement. La seconde est au moins égale à la première. Pour un poste fixe, mettre les distances à zéro et les deux vitesses à 1. |
| `start`, `exit` | Identifiants distincts du premier contrôle et de la fin effective. En cas de fins multiples, relier les fins compatibles à une sortie virtuelle de coût nul, sinon faire plusieurs plans. |
| `nodes` | Objet indexé par identifiant. Donner à chacun une `zone` fonctionnelle. Ajouter `beat` pour une information ou décision perceptible et `objective: true` pour un jalon exigé sur **toutes** les fins de ce plan. |
| `edges` | Liste de liaisons orientées avec `from`, `to` et `distance` praticable positive ou nulle. Décrire le retour séparément. Insérer un point intermédiaire pour deux chemins parallèles. |
| `main` | Liste ordonnée des lieux du départ à la sortie, sans détour facultatif. Décrire la route de découverte retenue. |
| `explore` | Facultatif. Parcours complet incluant les détours souhaités, leurs retours et la fin. |
| `targets` | Objet contenant les bornes du projet décrites ci-dessous. |

Sur chaque liaison, surcharger au besoin `speed` et `rush_speed` pour une échelle, un véhicule ou un changement d’allure. Indiquer `play_s` pour les secondes d’action hors déplacement. Si elles sont positives, préciser `action` et `rush_play_s`, compris entre 0 et `play_s`. Utiliser zéro en rapide si l’action est évitable. Renseigner `wait_s` pour le temps passif, toujours exclu de la durée active. Diviser une liaison à l’endroit de l’action, celle-ci étant comptée à l’arrivée.

Marquer `optional: true` sur un détour exclu du principal. Un raccourci facultatif reste analysé en rapide. Renseigner `needs` avec la liste des identifiants dont la visite est réellement exigée par le jeu avant le départ de cette liaison. Distinguer « entrer dans la salle » et « activer le courant » avec deux nœuds si nécessaire. Déclarer un objectif ne verrouille aucune porte. Cette séparation permet de repérer une victoire prématurée.

Les visites sont acquises définitivement. Pour un objet consommé, un changement de gravité ou une porte qui se referme, créer des états distincts et les liaisons possibles dans chacun. Distinguer aussi le retour après un combat déjà résolu pour ne pas le facturer deux fois. Tester en jeu les états dynamiques, les sauvegardes et les ressources finies.

## Choisir les seuils avant l’audit

- Exiger `main_min_s` et `main_max_s` positifs et ordonnés. Fixer `rush_min_s` entre 0 et `main_max_s`. Employer 0 si le jeu valorise une solution instantanée.
- Ajouter `min_distance` si une longueur utile minimale est justifiée, `min_objective_gap` pour la distance de chemin entre deux premières validations successives et `max_objectives_per_zone` pour la concentration par secteur. Regrouper les espaces effectivement joués ensemble sous une même zone. Examiner aussi les lignes de vue et portées en jeu.
- Définir éventuellement `max_quiet_s` pour les secondes de déplacement consécutives sans objectif, action ni événement déclaré et `max_wait_s` pour la somme passive d’un parcours. Un point technique de navigation ne coupe pas la mesure. Examiner les respirations voulues au cas par cas.
- Omettre les contraintes spatiales inadaptées au jeu. Conserver les mêmes seuils pour un avant/après sauf changement de besoin documenté.

## Vérifier si des répétitions gonflent le parcours principal

Sur `main`, conserver la première traversée de chaque liaison **orientée** à état de progression identique. Un aller et un retour sont donc deux traversées distinctes. La première visite d’un objectif ou d’un lieu cité dans un `needs` modifie la progression dès l’arrivée. Le départ est acquis dès le début. Après une telle validation, le premier passage sur une liaison déjà vue compte de nouveau. Repasser devant le même levier ou rejouer un `beat` ne valide rien de plus. Le contrôle ne s’applique ni à `explore` ni à `rush`.

Exemple avec trois visites identiques de l’atelier depuis le hall, sans nouveau jalon. Les accès au hall et à la sortie prennent ensemble 10 secondes sur 10 mètres. Chaque aller-retour à l’atelier ajoute 9 secondes de déplacement sur 14 mètres et 4 secondes d’action. Le parcours brut atteint 49 secondes actives et 52 mètres. Les deux retours supplémentaires avec leurs allers représentent 26 secondes et 28 mètres. Il reste 23 secondes et 24 mètres pour justifier les minima. Avec des seuils de 30 secondes et 30 mètres, examiner `REPEAT`, `SHORT` et `SMALL`.

Lire `routes.main.repetition` dans le JSON.

- `passages` identifie chaque passage supplémentaire par son numéro dans `segments`, à partir de 1, et celui de sa première occurrence (`first_segment`). Si deux détours partagent un seul tronçon, seul son passage supplémentaire est relevé. Chaque passage est compté au plus une fois, même dans des boucles imbriquées.
- `travel_s`, `play_s`, `active_s` et `distance` totalisent les contributions répétées. La durée active additionne déplacement et action. L’attente `wait_s` est déjà exclue et reste contrôlée séparément. Une répétition sans distance ni durée active est ignorée.
- `remaining_active_s` et `remaining_distance` additionnent les contributions conservées. Les contrôles `SHORT` et `SMALL` comparent ces valeurs à `main_min_s` et `min_distance`. Les mesures brutes de `routes.main` servent toujours à `LONG`, aux écarts entre objectifs, aux silences, aux attentes et à `sensitivity`.

Ces totaux isolent la part dépendante des répétitions. Les morceaux conservés ne forment pas nécessairement un itinéraire jouable. Un couloir partagé par des décisions différentes mérite une vérification en jeu. Une boucle unique, des lieux artificiellement renommés ou une durée d’action surestimée peuvent encore gonfler les totaux.

Pour une course à plusieurs tours obligatoires, représenter le compteur réel. Créer par exemple `ligne_tour_1` et `ligne_tour_2`, les déclarer comme objectifs et verrouiller la suite avec `needs`. Relier les secteurs de chaque tour à leur propre ligne dans l’ordre réel des contrôles. Vérifier que `rush` ne saute aucun tour. Pour un retour après transformation du décor, décrire les accès et actions effectivement disponibles avant et après le changement. Éviter de dupliquer des noms sans règle vérifiable.

## Lire les résultats

Consulter `fast_travel_normal_actions_s` pour savoir combien de temps prendrait le même trajet principal à vitesse rapide, avec les actions de découverte inchangées. Ce scénario permet de tester l’effet d’un dash ou d’un véhicule utilisé dès que possible. Régler `rush_speed` sur chaque liaison selon l’équipement réellement accessible.

Utiliser `sensitivity` pour identifier les hypothèses fragiles du parcours principal. Lire la marge sur le minimum en secondes (`margin_s`), la durée si toutes les actions prennent la moitié du temps (`half_action_time_s`) et la durée si l’action la plus longue disparaît (`without_largest_action_s`). Garder le trajet inchangé dans ces scénarios. Vérifier en priorité l’action désignée par `largest_action`. Ces simulations ne changent pas le verdict.

Lancer `python scripts/audit.py PLAN.json` depuis le dossier du skill. Ajouter `--json` pour les secondes exactes, la chronologie des arrivées actives (`segments`), les écarts (`gaps`), les parcours et les alertes. Le code 0 signifie que le modèle respecte les bornes déclarées, 1 signale des points à revoir, 2 une entrée invalide ou trop complexe.

| Signal | Enquête à mener |
| --- | --- |
| `NO_EXIT`, `SOFTLOCK`, `LOCKED_EDGE`, `UNREACHABLE` | Chercher la première transition impossible, la chute sans retour ou la clé derrière son verrou. Vérifier le chargement et la reprise. |
| `BYPASS`, `INVALID_ROUTE`, `OPTIONAL_IN_MAIN` | Confronter les déclencheurs réels à l’intention. Rejouer l’itinéraire rapide et les variantes signalées. |
| `SHORT`, `LONG`, `RUSH`, `SMALL` | Décomposer les écarts par séquence, comparer vitesses, transitions et activité utile. |
| `REPEAT` | Rejouer les traversées répétées qui ajoutent du temps actif ou de la distance. Confirmer les changements d’état, proposer un raccourci de retour ou déplacer les détours facultatifs vers `explore`. |
| `CLUSTER`, `CLOSE` | Vérifier les interactions possibles depuis une seule position, les angles et le sens des secteurs. |
| `QUIET`, `WAIT` | Localiser le tronçon, vérifier s’il apporte anticipation ou décision. Isoler les attentes techniques. |

Le calcul cherche la sortie de coût **actif** minimal par Dijkstra sur les états (lieu, jalons visités). Il signale les objectifs contournables sur toute sortie joignable et remonte les transitions depuis toutes les fins pour trouver les états piégés. Il ne chiffre qu’un trajet rapide en cas d’égalité. Les contrôles de durée et d’espacement portent uniquement sur les parcours détaillés. Au-delà de 50 000 états, découper par actes et vérifier les transitions entre actes. Une connexion absente des données, un saut imprévu ou un temps d’action gonflé peuvent fausser le diagnostic.
