# Démontrer qu’une évacuation reste possible pour le groupe

Utiliser cette vérification sur un départ à horaires, une fuite avec montée des eaux, une évacuation par vagues ou une extraction avec stocks de places limités. Choisir les joueurs, l’instant commun, les trajets praticables et les interruptions observées. Refaire le calcul pour plusieurs emplacements de départ, une arrivée tardive et les variantes où une sortie disparaît.

Conserver `scripts/audit.py` et `scripts/world.py` à côté de `scripts/extraction.py`. Depuis le dossier du skill, lancer avec Python 3.9 ou plus récent.

```sh
python scripts/extraction.py assets/extraction.json --json
```

## Cas des marais

Dans [le scénario fictif](../assets/extraction.json), une personne peut prendre le bac et deux peuvent utiliser le treuil. Ada peut prendre les deux sorties. Basile dépend du bac. Chloé subit une interruption supplémentaire. Réserver d’abord le bac à Ada laisserait Basile sur place.

| Joueur | Sortie attribuée | Prêt à | Trajet | Attente après arrivée | Maintien | Fin | Marge |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ada | Treuil | 20 s | 12 s | 6 s | 6 s | 44 s | 8 s |
| Basile | Bac | 14 s | 11 s | 5 s | 5 s | 35 s | 20 s |
| Chloé | Treuil | 28 s | 5 s | 9 s | 6 s | 48 s | 4 s |

Le treuil s’interrompt de 35 à 38 s. Chloé arrive à 33 s et doit encore s’interrompre de 40 à 42 s. Son premier maintien complet démarre à 42 s. Le calcul choisit d’attendre la bonne fenêtre. Dans un essai réel, chronométrer séparément les tentatives annulées et les actions accomplies pendant cette attente.

## Construire un scénario

Toutes les dates utilisent la même horloge en secondes, au millième près. Les durées et dates sont positives ou nulles. Pour chaque trajet, mesurer le déplacement et les franchissements nécessaires jusqu’au point d’activation. Les horaires d’ouverture et les délais de maintien sont traités à part. Une vitesse en ligne droite ne suffit pas lorsqu’une porte ou un obstacle impose un détour.

| Champ | Mesure |
| --- | --- |
| `name` | Nom de l’essai et de la variante de carte. |
| `players` | Table de joueurs nommés. `ready_s` donne la date de départ possible et `travel_s` les durées par sortie atteignable. Une sortie absente de cette table est inaccessible. |
| `exits` | Table de sorties avec `open_s`, `close_s`, `hold_s` et `capacity`. Une place est consommée par départ réussi. Les maintiens peuvent être simultanés. |
| `interruptions` par sortie | Liste facultative de plages communes sous la forme `[début, fin]`. Une menace présente à l’instant de validation annule le maintien. |
| `interruptions` par joueur | Table facultative par sortie atteignable. Chaque liste de plages s’ajoute à celle du site pour ce joueur seulement. |
| `min_margin_s` | Réserve minimale de temps entre la fin du maintien et la prochaine interruption ou fermeture. |
| `required` | Nombre de départs requis parmi les joueurs présents. Par défaut, tout le groupe. |
| `min_choices` | Nombre minimal de sorties distinctes disposant de la marge pour **chaque joueur** avant attribution des places. Par défaut, une. Choisir zéro si une personne volontairement bloquée appartient au scénario. |

Une fenêtre est ouverte au début et fermée à la fin. Le maintien doit se terminer **strictement avant** la fermeture ou l’interruption. Si la sortie ferme à 10 s et demande 4 s de maintien, une activation à 6 s arrive trop tard. À 5,999 s, elle laisse 1 ms de marge, suffisante pour une exigence de 1 ms exactement. Ajouter au seuil du projet les délais d’entrée, de réseau et de simulation pertinents après vérification dans le moteur.

## Lire les preuves

1. `players` contient chaque trajet et ses créneaux libres, après combinaison des interruptions. Une sortie proposant plusieurs créneaux ne compte qu’une fois dans `available`. Sans créneau complet, la liste `windows` est vide.
2. `possible` compte le maximum de personnes évacuables sans exigence de marge supplémentaire. `assigned` donne le maximum avec la réserve demandée. Tous les départs restent soumis aux capacités et aux horaires.
3. `assignment` fournit un témoin. Après avoir maximisé le nombre d’évacuations, le calcul maximise la plus petite marge du groupe affecté. Il peut volontairement retenir un créneau tardif mieux protégé. `finish_s` additionne `ready_s`, `travel_s`, `wait_s` et `hold_s`. Ne compter en temps de jeu actif que les périodes où le joueur agit réellement.
4. Si des personnes restent sans place, `bottleneck` identifie un groupe qui partage trop peu de sièges accessibles avec la marge choisie. `shortage` mesure le déficit de places joignables. Examiner le groupe entier, même si d’autres sorties ont encore de la capacité. `unassigned` concerne l’attribution proposée. D’autres attributions peuvent laisser d’autres personnes sur place.

| Signal | Vérification |
| --- | --- |
| `LOCAL_OPTIONS` | Comparer les itinéraires d’un joueur et vérifier les variantes où son unique sortie disparaît. |
| `NO_WINDOW` | Rétablir un trajet ou un créneau continu avant la fermeture. Tester le départ le plus tardif. |
| `TIGHT_WINDOWS` | La réserve de temps manque. Rejouer avec le délai d’activation réel et les interruptions. |
| `SEAT_CONFLICT` | Tester une place ou une route supplémentaire accessible au groupe en conflit. |

Ce calcul suppose des trajets indépendants et des évacuations simultanées autorisées. Si le départ attend plusieurs joueurs, bloque une file d’attente, partage une cabine à plusieurs horaires ou réutilise un véhicule, représenter seulement les créneaux réellement indépendants et tester l’ordonnancement dans le jeu. Les interruptions sont des scénarios fixes. Une arrivée avant l’ouverture suppose un lieu où attendre. Vérifier la survie à cet endroit et les mouvements de la menace.

Le code 0 indique que les seuils choisis sont respectés. Le code 1 signale un écart. Le code 2 refuse une entrée invalide ou trop grande. Le modèle accepte jusqu’à 128 joueurs, 128 sorties et 128 plages par liste d’interruptions, dans la limite de 200 000 combinaisons de trajets et d’interruptions.
