# Changer d’époque, d’étage ou de configuration sans piéger le joueur

Enregistrer les appuis et les passages après chaque transformation de la scène. Un pont praticable à marée basse peut manquer à marée haute. Un levier qui permet de partir peut aussi condamner le retour. Tester ce que le joueur peut réellement déclencher depuis chaque lieu.

```sh
python scripts/shifts.py assets/shifts.json --json
```

Dans [le phare à deux marées](../assets/shifts.json), le joueur rejoint une passerelle, change de marée, inverse une vanne et atteint un atelier. La bobine obtenue sert à basse mer. Le trajet conforme le plus rapide dure **18 700 ms**, avec 15 états accessibles. Le trajet suppose que les deux sites homologues sont praticables.

## Décrire la scène

1. Indiquer `name`, `unit`, `dimensions` (2 ou 3) et `body_height`, hauteur de la capsule incluant la marge voulue. Renseigner `start` et `exit` sous forme de paires `[configuration, lieu]`. La sortie termine immédiatement la partie, même si la progression est incomplète.
2. Dans chaque entrée de `worlds`, donner les lieux dans `sites`. `at` désigne le point d’appui dans un repère commun. `floor` confirme la présence d’un support praticable et `headroom` sa hauteur libre, dans la même unité que la capsule. Pour une gravité différente, mesurer le dégagement selon la verticale de destination et transformer les appuis vers le repère commun. `max_drift` contrôle la distance entre les deux points, sans calculer une transformation de rotation.
3. Décrire dans `links` les passages validés en jeu, de `from` vers `to`, avec le temps `ms`. `both` autorise les deux sens au même coût. Ajouter deux liaisons pour des trajets asymétriques.
4. Dans `shifts`, chaque transition dirigée donne deux paires `from` et `to`, son délai `ms`, son `max_drift` et le booléen `return`. Mettre `return` à vrai quand **le même lieu dans la configuration de départ** doit rester accessible, éventuellement par une autre transition. Décrire séparément le chemin inverse. Un retour n’impose pas de perdre les gains.
5. Les lieux, liens et transitions acceptent `needs` et `without`. Ces listes imposent la présence de tous les éléments demandés et l’absence de tous les éléments interdits. Une transition grisée dans le moteur doit avoir une garde équivalente. Si elle reste disponible mais aboutit dans le vide, conserver le défaut dans les données.
6. `initial` définit les états déjà actifs. Un lieu donne automatiquement les gains permanents de `grant`. Un interrupteur dans `toggle` associe son nom au temps d’action positif en millisecondes. L’action inverse le booléen pour toutes les configurations. Les gains permanents et les interrupteurs ont des noms distincts. Le lieu doit rester praticable avant et après l’action. Une chute voulue doit être représentée par un trajet explicite.
7. `required` énumère les gains ou interrupteurs qui doivent être actifs à la fin. Ils ne verrouillent pas automatiquement les liens menant à la sortie. C’est cette séparation qui révèle une fin prématurée. `min_ms` fixe éventuellement la durée minimale d’une fin conforme.

## Reproduire et corriger

| Modification isolée de l’exemple | Signal | Vérification en jeu |
|---|---|---|
| Retirer `needs` sur le lien de la passerelle au phare à basse mer | `SHIFT_BYPASS`, sortie possible dès 7 000 ms | Arriver sans la bobine. Vérifier le verrou, la collision et le déclencheur de fin. |
| Ramener `headroom` du ponton à 1,60 m | `SHIFT_LANDING` puis `SHIFT_EXIT` | Essayer le changement avec le personnage chargé. Repositionner l’appui ou désactiver la transition avant la validation. |
| Supprimer le trajet de retour depuis l’atelier en retirant `both` | `SHIFT_RETURN` et `SHIFT_EXIT` | Tester la sortie après la prise de la bobine. Un téléporteur d’extraction doit rejoindre un lieu praticable. |

`SHIFT_TRAP` indique un état sans fin conforme alors qu’une autre branche réussit. `trapped` donne le chemin à rejouer. `SHIFT_UNUSED` signale une transition qui ne devient jamais disponible. `SHIFT_SHORT` porte sur la voie conforme la plus rapide. Pour relire un retour impossible, suivre `return_example.before` puis déclencher le basculement nommé. Chaque étape du rapport fournit les états actifs et l’horodatage cumulé.

Le calcul explore les états par temps croissant puis remonte les chemins depuis les sorties et les lieux de retour. Il suppose des choix volontaires et des durées fixes. Pour un basculement imposé par une horloge ou un adversaire, déclencher aussi l’événement dans le moteur pendant une course, un saut et une reprise. Un appui déclaré praticable ne remplace pas le test des collisions et de la pente.

Limites de 16 configurations, 256 sites et 1 024 liens par configuration, 256 changements et 64 états binaires. `max_states` vaut 20 000 au plus. `SEARCH_LIMIT` indique une recherche incomplète. Ne pas déduire une impossibilité de l’absence de témoin dans ce cas. Le code de sortie est 0 si les règles sont respectées, 1 en présence d’écarts ou d’une recherche incomplète et 2 pour des entrées invalides.
