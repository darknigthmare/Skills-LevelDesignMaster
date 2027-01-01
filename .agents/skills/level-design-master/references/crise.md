# Jouer une crise persistante

Un couloir noyé, une panne ou la rupture d’un pont doivent modifier ce que le joueur peut encore faire. Construire plusieurs réponses avec une conséquence visible, une fenêtre d’action lisible et une possibilité de récupération. Vérifier l’état du monde après reconnexion et lors du retour sur les lieux.

```sh
python scripts/crisis.py assets/crisis.json --json
```

Le [scénario Estuaire](../assets/crisis.json) se déroule pendant une crue. Les temps sont des hypothèses pour cette séquence locale. Le joueur dispose de 66 secondes pour sauver les mécaniciens puis évacuer par le bac ou une nacelle. Les incidents surviennent selon la même horloge quel que soit le chemin choisi.

| Instant | Changement | Choix qui en dépend |
| --- | --- | --- |
| 6 s | La passerelle cède définitivement. | Partir assez tôt ou descendre par la galerie. |
| 12 s | Le réseau tombe. | Rétablir le courant pour le monte-charge et la dérivation ou rejoindre le toit par l’escalier. |
| 31 s | La galerie se remplit si la dérivation est fermée. | Ouvrir à temps pour empêcher la crue, ou vider la galerie après la montée des eaux. |
| 50 s | Le ponton est arraché. | Quitter le quai par l’échelle si l’embarquement n’est plus possible. |

## Tester le scénario

- La traversée directe suivie du rétablissement du courant, de la dérivation et du départ du bac aboutit en 44,1 s. Le temps actif prévu est de 36,1 s, le solde de 8 s correspond aux signaux et à la réaction. La meilleure évacuation aérienne a lieu à 54,4 s.
- La balise facultative rapporte 30 points en plus des 100 du sauvetage. En prenant la passerelle, il reste possible d’embarquer à 49,7 s. Par la galerie, le ponton serait détruit pendant l’embarquement. Le détour par le toit permet de terminer à 64,4 s, à 1,6 s de l’échéance.
- Dans une copie, retirer la commande `échelle`. Le détour tardif vers la balise produit `CRISIS_DEAD` alors que deux sorties restent accessibles sur d’autres branches. Reprendre le témoin `trap.order`, rétablir l’alternative et recommencer. Un chemin gagnant ne suffit pas à valider toutes les décisions.
- Passer `deadline_ms` à 44 099 pour vérifier l’échec des deux fins. Relever les temps avec le vrai contrôleur, les assistances, la caméra et les entrées les plus lentes avant de figer ces seuils.

## Décrire la séquence

- Fournir `name`, `build`, `locations`, `start`, `initial`, `required`, `deadline_ms`, `reaction_ms`, `events`, `actions`, `outcomes` et `rewards`. Changer la version à chaque modification des règles. Tous les temps sont des millisecondes entières relatives au début de la crise.
- Les états binaires présents figurent dans `initial`. Les noms dans `permanent` ne peuvent jamais être supprimés. Employer deux états distincts pour une destruction irréversible et une réparation réversible. L’absence d’alimentation peut être corrigée, une passerelle détruite restera détruite.
- `events` est une liste triée d’incidents avec `id`, `at_ms` et `label`. Les incidents à la même date suivent l’ordre déclaré. Chacun est évalué une seule fois à sa date. Un incident dont les conditions ne sont pas réunies est ignoré définitivement.
- `actions` associe chaque identifiant à `from`, `to`, `ms` et `label`. Un trajet peut revenir sur le même lieu pour effectuer une manipulation. Un geste est à usage unique, sauf avec `repeatable: true`. Prévoir des commandes distinctes pour le trajet aller et le retour. Les durées actives doivent rester strictement positives.
- Les conditions facultatives `needs` et `without` exigent la présence ou l’absence de tous les états listés. Les effets `grant` et `remove` prennent effet à la fin de la commande ou à la date d’un incident. `reward` désigne une entrée de `rewards` dont les points ne sont acquis qu’une fois, même si plusieurs actions ou incidents la citent.
- Un `signal` donne `label`, `at_ms` et `until_ms`. Le départ est possible après `reaction_ms` à partir du plus tardif entre le signal et la fin de la commande précédente. L’action entière doit tenir dans la fenêtre et avant l’échéance globale. L’égalité avec la limite est admise. Un incident à l’instant exact de l’arrivée passe avant les effets de l’action. Si un prérequis disparaît pendant le trajet, le simulateur rejette cette commande avant son engagement. Dans le moteur, scénariser explicitement une chute ou un repli si ce comportement est voulu.
- Chaque entrée de `outcomes` nomme un lieu terminal distinct `at`, un `label` et éventuellement des conditions. L’entrée dans ce lieu termine la partie. `required` contient les états indispensables à toutes les fins. Une fin atteinte sans les conditions requises signale `CRISIS_BYPASS`.

## Exploiter le graphe

`audit(spec)` renvoie les nœuds de `graph` dans l’ordre de leur identifiant. Commencer à l’indice 0. Afficher `locations[node.location]`, `remaining_ms`, `flags`, `rewards` et `points`. Pour chaque entrée de `node.choices`, afficher le libellé de `actions[edge.action]`. Au clic, afficher les incidents de `edge.events` puis passer à `graph[edge.target]`. `grant`, `remove` et `gain` indiquent les changements nets de la transition. `margin_ms` donne le décalage encore possible après le départ prévu, jusqu’à la première interruption. Cette marge concerne une seule commande.

`outcomes` donne le trajet le plus rapide vers chaque issue conforme. `fastest` choisit le premier de ces temps. `best_score` retient la meilleure récompense, puis la fin la plus rapide. Les témoins exposent `path` pour les nœuds et `order` pour les commandes, avec le temps actif et le temps d’attente séparés. `can_finish` indique si une suite gagnante existe depuis ce point.

La politique `earliest` teste toutes les suites de commandes disponibles au plus tôt, en incluant les attentes imposées par les signaux. Elle ne balaie pas chaque milliseconde d’hésitation libre. Modéliser une attente stratégique comme une action explicite ou la tester avec `delay_ms`. `CRISIS_TIMING` repère une commande jamais réalisable pour des raisons de calendrier, `CRISIS_UNUSED` une commande jamais atteinte ou sans les bons prérequis. Une exploration interrompue signale `CRISIS_LIMIT` et `complete=false`. Dans ce cas, les chemins observés restent des exemples, la valeur inconnue est `null` et l’optimalité ne peut pas être conclue. Limites de 2 500 états par défaut, au plus 5 000 avec `max_states`, et 12 000 transitions.

## Sauvegarder et simuler le temps humain

Depuis le dossier du skill, utiliser Python avec les modules de `scripts` disponibles.

```python
from pathlib import Path
import json
import sys
sys.path.insert(0, "scripts")
import crisis

p = json.loads(Path("assets/crisis.json").read_text(encoding="utf-8"))
s = crisis.start(p)
s = crisis.step(p, s, "traverser", revision=0)
s = crisis.step(p, s, "secourir", revision=1)
texte = crisis.dump(p, s)

reprise = crisis.load(p, texte)
assert crisis.step(p, reprise, "secourir", revision=1) == reprise
assert reprise["state"]["points"] == 100
for choix in crisis.options(p, reprise):
    print(choix["action"], choix["margin_ms"])
```

Conserver la révision lue et le même `delay_ms` en cas de retransmission. Une répétition exacte à cette révision est sans effet. Une commande différente à la même révision est refusée. La reprise vérifie la version et le scénario puis reconstruit l’état depuis le journal de 5 000 entrées au maximum. Cette cohérence locale ne remplace pas l’autorité du serveur pour les sauvegardes partagées.

`step(p, reprise, None, delay_ms=1500)` laisse s’écouler 1,5 s en appliquant les incidents intermédiaires. Pour une commande avec `delay_ms`, le délai est le temps total de réflexion avant tentative et inclut le temps éventuellement déjà consacré à réagir au signal.

`crisis.Live(p, reprise)` utilise une horloge monotone. Appeler `snapshot()` pour afficher le compte à rebours actualisé ou sauvegarder à la pause et `act("relancer")` pour valider la commande. L’horloge mesure la réflexion réelle. Le déplacement et la manipulation consomment immédiatement leur budget simulé. Ne pas facturer une deuxième fois ces durées en attendant la fin d’une animation. En cas de fermeture du passage, laisser le joueur choisir un repli à partir du dernier état observable. La reprise depuis une sauvegarde suspend le temps passé hors jeu.
