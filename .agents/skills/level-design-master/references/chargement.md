# Précharger un monde traversé à grande vitesse

Mesurer si les collisions, le sol et les repères visuels arrivent **avant** le joueur. Relever le trajet le plus rapide avec les boosts et les retours brusques. Tester séparément la progression ordinaire, le trajet inverse et la plateforme cible la plus contrainte. Contrôler d’abord les éléments jouables puis les détails facultatifs. Si ces groupes partagent le même canal de lecture, les inclure dans la même simulation.

Depuis le répertoire du skill, lancer la [navette des falaises](../assets/streaming.json).

```sh
python scripts/streaming.py assets/streaming.json --json
```

## Préparer la traversée

| Champ | Mesure |
| --- | --- |
| `route` | Liste de couples [distance cumulée en mètres, temps écoulé en millisecondes]. Commencer à [0, 0]. Les deux valeurs augmentent strictement. Ajouter un point à chaque changement de vitesse. Un demi-tour continue à augmenter la distance. |
| `rate_mib_s` | Débit soutenu en Mio/s disponible pour ces zones. Le mesurer sous charge. |
| `budget_mib` | Mémoire restante en Mio après les allocations permanentes. |
| `warmup_ms` | Temps réellement disponible avant le départ. Zéro pour un lancement à froid sans préparation. |
| `zones` | Liste des groupes de ressources pouvant entrer et sortir indépendamment. Donner à chacun un `id` unique. |
| `transfer_mib` et `resident_mib` | Volume lu et mémoire réservée pour ce groupe. Compter une dépendance partagée une seule fois dans une zone dédiée. |
| `visits` | Couples [entrée, sortie] en mètres cumulés, ordonnés et sans recouvrement pour une même zone. Inclure la première vue utile et le dernier usage des collisions. Garder les revisites sous le même identifiant. |
| `lead_m` | Distance d’anticipation avant chaque entrée. |
| `hold_m` et `latency_ms` | Distance de conservation après la sortie et délai fixe avant chaque transfert. Zéro par défaut. |

Donner un `name` et des entiers de 0 à un milliard. Débit, budget et tailles doivent être strictement positifs. Limites de 50 000 relevés, 2 000 zones et 20 000 visites.

## Interpréter le rapport

La simulation interpole la progression entre relevés. Elle réserve la mémoire dès la demande et la rend à la fin de la conservation, au plus tard en fin de parcours. Les réservations d’une même zone qui se touchent ou se chevauchent fusionnent. Une demande à la distance zéro commence à l’ouverture du temps de préparation. Entre zones différentes, les libérations précèdent les réservations simultanées.

Un canal unique traite les demandes dans l’ordre d’arrivée. À égalité, la première zone nécessaire passe devant, puis l’identifiant départage. Chaque chargement occupe le canal pendant sa latence et la lecture. Une réservation expirée annule le travail restant. Le budget sert à signaler une surcharge. La simulation ne retarde aucune lecture pour économiser la mémoire.

- `peak` donne le premier maximum de mémoire, son instant et les zones en cause. Pour `MEMORY`, essayer de dissocier les textures lourdes des collisions, réduire la conservation ou déplacer une demande.
- `visits` indique le temps d’absence `late_ms` à chaque visite. `STREAM_LATE` indique une arrivée tardive. `MISSED_ZONE` signifie que toute la visite s’est déroulée sans les ressources. Deux zones peuvent manquer au même moment. Éviter d’additionner les retards pour estimer un temps de blocage global.
- `load_index` pointe vers `loads` à partir de zéro. Lire les instants de demande, de début, de disponibilité et de libération. La valeur `null` dans `start_ms` indique une annulation dans la file. La même valeur dans `ready_ms` indique un transfert inachevé. `reloads` compte les nouvelles demandes après libération.
- `suggested_lead_m` estime la distance à prévoir en remontant la trace depuis la première entrée de chaque réservation. Le calcul déduit le service complet et l’attente jusqu’à la disponibilité du canal, même si la demande a expiré entre-temps. Si ce délai remonte avant le départ, `required_warmup_ms` donne la préparation totale nécessaire. Arrondir par excès. **Relancer après modification** car anticiper peut changer la file et le pic mémoire.

## Reproduire un défaut

L’exemple parcourt 900 m en 30 s. Le pic atteint 630 Mio à 11 s et le port est rechargé au retour. Dans une copie, réduire `lead_m` du tunnel de 160 à 40. À 40 m/s, la demande commence à 14 s et le tunnel est nécessaire à 15 s. Le service dure 3,25 s. Le rapport signale `STREAM_LATE` pendant 2 250 ms. Tester 130 m puis refaire la traversée avec les reprises réelles du moteur.

Le code 0 indique une traversée conforme au modèle, 1 un écart et 2 une entrée invalide. Vérifier en jeu les pertes de débit, décompressions parallèles, caches, pauses, téléportations et changements de priorité. Une file sans retard ne garantit ni la cadence d’image ni la disponibilité réelle des objets.
