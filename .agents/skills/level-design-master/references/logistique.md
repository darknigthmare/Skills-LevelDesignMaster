# Chronométrer une chaîne de production

Vérifier si la géographie d’un builder laisse réellement le temps de construire, transporter et assembler une commande. Mesurer les allers chargés et les retours à vide par le chemin praticable. Garder les chargements, files de quai ou animations obligatoires dans les délais là où ils se produisent. Compter une même opération une seule fois.

Depuis le dossier du skill, lancer avec Python 3.9 ou plus récent.

```sh
python scripts/logistics.py assets/logistics.json --json
```

## Reproduire un goulot de livraison

Sur [le chantier des pontons](../assets/logistics.json), un ponton consomme deux planches et une ferrure. Le trajet depuis la scierie impose la cadence. Le chantier demande six pontons en 120 s, un premier en 30 s et un potentiel de quatre par minute.

| Variante de la scierie | Première livraison finale | Sixième livraison | Livrés à 120 s | Plafond de la chaîne |
| --- | ---: | ---: | ---: | ---: |
| Aller de 7 s, un chariot | 27 s | 87 s | 8 | 5 par minute |
| Aller de 19 s, un chariot | 39 s | 159 s | 4 | 2,5 par minute |
| Aller de 19 s, deux chariots | 39 s | 97 s | 7 | 5 par minute |

Pour reproduire les deux variantes, passer `workshops.scierie.transport.go_s` à 19 puis `fleet` à 2. Un deuxième chariot permet d’atteindre la quantité demandée dans les temps. La première livraison arrive toujours trop tard. Essayer de rapprocher le dépôt, d’ouvrir un raccourci ou d’avancer une partie du stock au début de la mission si l’économie l’autorise. Tester ensuite la pénurie sur les autres chantiers et la reprise de partie.

## Déclarer les ateliers

Le modèle accepte des quantités et des durées entières en secondes. Les valeurs sont strictement positives sauf `initial` et `back_s` qui peuvent valoir zéro.

| Champ | Mesure |
| --- | --- |
| `name`, `horizon_s` | Nom de l’essai et dernière seconde observée. Prévoir une marge après l’échéance pour observer un retard. |
| `goal` | `workshop` nomme le dernier atelier. `amount` unités doivent parvenir au chantier avant ou à `by_s`. Facultativement, `first_by_s` borne la première livraison et `min_per_min` fixe une exigence de cadence durable. |
| `workshops` | Table nommée des ateliers. Chaque atelier produit une seule sorte de bien pour un client unique. Plusieurs fournisseurs peuvent alimenter la même recette. |
| `machines`, `cycle_s`, `batch` | Nombre de postes parallèles, durée d’un cycle et unités produites par poste à la fin du cycle. |
| `needs` | Quantités consommées au lancement d’un cycle par poste, indexées par atelier fournisseur. Sans recette, la production primaire suffit à lancer un cycle. |
| `store`, `initial` | Capacité de sortie et stock déjà produit à la seconde zéro, nul par défaut. Les lots en cours réservent leur place à la sortie. |
| `transport` | Chaque atelier possède une flotte dédiée de `fleet` véhicules identiques de capacité `payload` chacun. `go_s` inclut le temps jusqu’à remise de la cargaison. `back_s` inclut le délai avant disponibilité au départ. |
| `transport.buffer` | Capacité de réception réservée à cette ressource chez le client. Les marchandises en route y réservent leur place. Obligatoire sauf pour le dernier atelier qui livre directement la commande. |

Les recettes forment un arbre orienté vers le dernier atelier. On peut séparer un fournisseur partagé en deux allocations seulement si le jeu réserve effectivement les moyens correspondants à chaque client. Pour étudier une boucle d’investissement ou des décisions concurrentes, utiliser aussi [le test économique](economie.md) et [l’exploration des choix](choix.md).

## Ordre des événements

1. Chaque seconde, terminer les cycles, recevoir les livraisons et rendre les véhicules revenus. La livraison à la seconde de l’échéance compte. Le dernier instant de l’horizon comptabilise ces événements et ne lance aucune nouvelle opération.
2. Traiter le chantier final puis remonter vers les producteurs de base. Expédier immédiatement les biens disponibles dans la limite des véhicules et des places de réception. Le dernier véhicule peut partir incomplet. Les réservations empêchent une seconde cargaison de prendre la même place.
3. Démarrer simultanément autant de cycles que possible avec les machines libres, le stock de tous les intrants et les places disponibles en sortie. Un cycle ne consomme rien si un seul ingrédient manque. Les livraisons continuent après satisfaction de la commande jusqu’à l’horizon.

## Lire les preuves

- `first_s` indique la première remise finale, `goal_s` la seconde où la quantité demandée est atteinte. `null` signifie que cette livraison n’a pas été observée dans l’horizon simulé. `by_due` compte les biens remis à l’échéance et `delivered` le cumul à la fin.
- `workshops` restitue les stocks par source. `ready` est disponible au départ, `inbound` est en route et `received` est chez le client en attente de consommation. `busy` compte les machines encore occupées, `away` les véhicules engagés. `produced`, `shipped`, `deliveries` et `consumed` comptent respectivement les unités produites, expédiées, reçues et consommées. `trips` compte les voyages commencés.
- `busy_machine_s`, `input_wait_machine_s` et `output_wait_machine_s` comptent les secondes cumulées par machine en production, en attente d’ingrédients et en attente de place en sortie. Leur somme égale `machines × horizon_s`. L’absence de place est imputée en premier.
- `fleet_wait_s` et `buffer_wait_s` mesurent les secondes où des biens prêts restent à quai faute de véhicule ou de place chez le client. La saturation du tampon de réception est imputée en premier.

`ceiling_per_min` est une borne supérieure théorique, indépendante du stock initial. Le calcul ramène les débits de chaque maillon en unités finales par minute selon les quantités de recette et les lots. Il prend le minimum entre capacité des machines avec place de sortie, capacité de transport par aller-retour et place de réception pendant le trajet. `limiting` désigne les contraintes qui atteignent ce minimum. Un plafond inférieur à la cadence demandée prouve son impossibilité durable dans le modèle. Un plafond suffisant ne garantit pas la cadence réelle. Des départs incomplets, une arrivée mal synchronisée ou des attentes peuvent encore la réduire.

Le code 0 indique que les échéances testées sont respectées sans impossibilité détectée. Le code 1 signale un lot sans place (`STORE`), une recette incompatible avec son tampon (`BUFFER`), une cadence impossible (`RATE_CEILING`), une première livraison tardive ou absente (`LATE_FIRST`, `NO_DELIVERY`) ou une quantité trop faible à l’échéance (`DEADLINE`). Le code 2 indique une entrée invalide. Limites de 128 ateliers, un million d’ateliers-secondes et un milliard par entier d’entrée.

Comparer les résultats à une partie réelle avec les mêmes stocks et distances. La simulation suppose des temps fixes, une flotte indépendante par trajet, une production primaire continue et des départs immédiats. Vérifier en jeu les files partagées, interruptions, aléas, carburant, travailleurs, maintenance et variations de vitesse.
