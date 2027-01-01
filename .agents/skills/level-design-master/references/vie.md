# Donner une fonction au décor et une journée à ses occupants

Partir d’une action observable. Dans l’atelier d’Estuaire, une cheffe de quart et un mécanicien doivent échanger un diagnostic avant réparation. Une vigie traverse la salle. Lors de la montée des eaux, deux accès ferment. Le dernier passage doit absorber la circulation de quatre personnes. C’est cette séquence qui justifie les postes, les accessoires et le dégagement.

Depuis le dossier du skill, exécuter les deux exemples indépendamment ou vérifier leur raccord en Python.

```sh
python scripts/dressing.py assets/dressing.json --json
python scripts/routines.py assets/routines.json --json
```

## Déduire les quantités avant de poser les objets

Adapter la [fiche de la salle](../assets/dressing.json). La grille utilise `#` pour un mur, `.` pour une case libre, `=` pour un passage réservé et `D` pour une porte. Indiquer `cell_m` en mètres par case. Compter dans la surface les cases accessibles depuis la première porte, réservations comprises. Seules les cases libres reçoivent du mobilier ou un point d’usage.

- `peak` décrit le nombre maximal de personnes à servir pour chaque usage à pleine activité. `activity_pct` mesure l’activité maintenue et `abandoned_pct` la portion délaissée. Fixer ces ratios d’après la fiction et les horaires du lieu. `history` énumère les événements dont il reste une trace visible.
- Chaque famille de `sets` cite un `use` de la table et un `state`. Pour `active`, le facteur vaut la fraction d’activité multipliée par la fraction entretenue. Pour `fixed`, le facteur vaut 1. Pour `abandoned`, il vaut la fraction délaissée. Pour `trace`, il vaut 1 si `event` figure dans l’historique, sinon 0.
- Donner la capacité `people_per_set`, la surface couverte `m2_per_set`, ou les deux. Pour chaque base, multiplier la fréquentation ou la surface par le facteur, diviser par l’unité, puis arrondir au supérieur. Prendre le maximum des besoins calculés et de `minimum`, plafonné par `limit`. Quand le facteur est nul, toute la famille disparaît, même avec un minimum. Un besoin de service supérieur au plafond d’une famille active ou fixe déclenche `SERVICE_CAP`.
- Décrire `props` et les contraintes physiques de la famille selon les [recettes de mobilier](mobilier.md). Un établi est un support, la clé à vanne et le joint de rechange sont deux accessoires posés dessus. L’emprise compte le meuble au sol une seule fois.
- `max_floor_pct` borne l’emprise cumulée sur la surface accessible. Les minima sont réservés en premier, ainsi qu’une case d’usage par ensemble. Puis les ajouts servent la plus grande `priority`, par tours en cas d’égalité. `DRESS_FLOOR` indique que même les minima ne rentrent pas. `DRESS_SHORT` signale une quantité inférieure à la cible après allocation ou placement. Le programme conserve ces écarts même si une implantation partielle est possible.

Le [placeur](../scripts/furniture.py) teste les positions, supports, orientations et accès. Les paramètres `min_gap`, `seed` et `max_states` règlent l’espacement, la variante et le budget de placement. La sortie distingue `needs`, `counts`, `groups`, `placements` et `posts`. Sur les 132 m² accessibles de l’exemple, les 8 ensembles comportent 22 objets, dont les emprises au sol consomment 14 cases sur les 29 autorisées. Le bac de rétention porte de la vase parce qu’une crue a eu lieu. Le support calciné reste absent.

## Brancher les horaires au décor

La [fiche de circulation](../assets/routines.json) conserve un instantané de la grille meublée et des postes. Les cellules `F` sont bloquées. Vérifier ce raccord si les deux fiches servent au même scénario. Le script suivant s’exécute depuis le dossier du skill.

```python
from pathlib import Path
import json
import sys
sys.path.insert(0, "scripts")
import dressing, routines

def read(name):
    return json.loads(Path("assets", name+".json").read_text(encoding="utf-8"))

decor = dressing.audit(read("dressing"))
horaires = read("routines")
resultat = routines.audit(horaires, decor)
print(routines.render(resultat))
```

Pour examiner les déplacements hors ligne, ajouter ces lignes à la suite et ouvrir `atelier.html` dans un navigateur. Sélectionner une personne pour suivre son trajet, puis avancer jusqu’à l’alerte pour vérifier les accès fermés. Sélectionner un meuble pour localiser son emprise et ses accessoires.

```python
import life_html
with Path("atelier.html").open("x", encoding="utf-8") as file:
    file.write(life_html.page(decor, resultat))
```

Une divergence interrompt ce contrôle. Lors d’un changement délibéré du décor, `routines.bind(horaires, decor)` produit une nouvelle fiche avec les `posts` et la `grid` actualisés. Revoir les départs, portes, tâches et points de passage manuels avant de sauvegarder cette fiche côté projet. Un décor non résolu ne peut pas alimenter les horaires.

## Simuler les conflits et la relève

1. Calibrer `tick_ms` en divisant la largeur d’une case par la vitesse de marche, puis convertir en millisecondes. `ticks` donne l’horizon complet. Le modèle autorise un pas orthogonal par intervalle. Les acteurs partagent cette vitesse et occupent une case chacun.
2. Chaque poste correspond à une liste d’emplacements utilisables. Sa capacité physique vaut le nombre de cases distinctes. Les `waypoints` ajoutent les espaces d’attente, de circulation et de repli. Aucun de ces points ne peut recouvrir un autre poste.
3. Décrire chaque acteur par un `role`, un `start` et un `agenda` ordonné. Chaque tâche possède une destination `post`, une `action` et une durée `ticks`. `after` retarde le début du déplacement jusqu’au pas indiqué depuis le début de la phase. Une tâche commence au plus tôt au pas suivant l’arrivée. `loop: true` répète une ronde. Une personne ayant terminé attend sur sa dernière case.
4. Employer `meet` pour une interaction coordonnée entre au moins deux personnes. Elles partagent un identifiant unique de rencontre, un poste, une phase et une durée. Leurs emplacements doivent former un bloc contigu. Les actions ne commencent que lorsque tous les participants sont prêts. Un programme en boucle ne porte pas de rencontre.
5. Pour `incident`, donner `name`, `at`, `closed` et `deadline`. Ces deux instants sont des nombres absolus de pas. Les accès ferment après le pas `at` et avant le suivant. L’alerte remplace les programmes ordinaires, avec `response.delay` pas de réaction par acteur puis un `response.agenda` de repli. Terminer au pas `deadline` est accepté. Prévoir une action d’arrivée au refuge pour chaque acteur.

La priorité de circulation favorise les attentes consécutives, puis tourne entre les identifiants. Le trajet est recalculé à chaque pas en tenant compte des positions réservées. Un acteur peut suivre un autre qui libère une case. Deux acteurs ne peuvent ni échanger frontalement leurs positions ni occuper la même case. Cette règle locale peut produire une file sans solution spontanée. Revoir alors les dégagements ou décaler les départs. Le modèle ne prouve pas qu’aucun autre horaire ne fonctionne.

## Lire les preuves

- `frames` contient la position initiale au pas 0 puis les positions, modes et actions après chaque pas. Multiplier `tick` par `tick_ms` pour l’horodatage. `events` conserve les tâches terminées, les échanges validés et l’instant de l’incident. `peak` mesure les occupations physiques, y compris les traversées.
- `actors` donne les déplacements, les attentes de circulation `wait`, les attentes de partenaire `meet_wait`, les rondes complétées et l’instant de fin de la dernière phase. Le champ `response_at` est le premier pas où l’acteur peut réagir. `max_conflict_ticks` borne l’attente de circulation cumulée par acteur sur les deux phases.
- `QUEUE_LONG` localise une file excessive. `ROUTINE_BLOCKED` indique une impasse même en retirant les autres acteurs. `DOOR_OCCUPIED` signale un accès fermé sous un acteur. `MEET_MISSED`, `PATROL_SHORT`, `AGENDA_SHORT` et `RESPONSE_LATE` distinguent rencontre manquée, ronde incomplète, horaire trop court et repli tardif.
- `max_states` borne les cases examinées par les recherches de déplacement. `ROUTINE_LIMIT` donne `complete: false` et conserve les derniers pas entiers simulés. Découper au besoin les groupes par zone et par phase. Limites de 16 acteurs, 64 cases par axe et 12 000 couples acteur-pas.

Dans la démonstration, Lise et Yann terminent la transmission à 12 s. L’alerte ferme deux accès à 25 s. Les quatre acteurs rejoignent le quai au plus tard à 43 s pour 46 s autorisées. Ramener `incident.deadline` de 92 à 85 rend la dernière arrivée trop tardive. Ajouter `[8,3]` aux fermetures condamne la dernière voie. Refaire ces essais avec les collisions, animations, vitesses individuelles et portes du moteur.
