# Peupler un lieu et contrôler sa jouabilité

## Déduire les quantités de la fonction du lieu

Partir du chemin praticable, des usages du lieu, de la caméra et de la capacité du joueur. Comparer à une zone déjà testée dans le projet. Justifier chaque fourchette dans la fiche de niveau. Un refuge vide de menaces ou un boss seul peuvent être parfaitement adaptés.

| Groupe | Comment fixer les bornes par secteur | Vérification en jeu |
| --- | --- | --- |
| Décor et accessoires | Reconstituer la chaîne d’activité du lieu. Placer d’abord machines, mobilier et accès, puis les outils à portée de leurs utilisateurs, enfin les traces d’usage et variantes. Compter les postes utiles, les emplacements disponibles et les silhouettes lisibles. | Observer depuis chaque entrée. Éliminer les doublons, les objets flottants et les fausses prises interactives. Vérifier pivot, support, taille, ouverture des portes, collisions et visibilité. |
| Ennemis | Placer guetteur, patrouille ou renfort selon la mission, les accès et les informations dont dispose la faction. Estimer combien de menaces distinctes le joueur peut lire et contrer simultanément. | Rejouer sans attaque préventive, avec l’équipement minimal puis en fuite. Tester première ligne de tir, annonce des renforts, navmesh, congestion, repli et reprise. |
| Alliés et civils | Déduire les effectifs des postes et de l’horaire. Réserver un point d’activité et un abri par groupe, ainsi qu’un déplacement cohérent entre les deux. | Tester un allié en retard, la traversée de portes, l’évacuation et l’accès à une interaction lorsque le groupe suit le joueur. |
| Ressources | Estimer la consommation pour la prochaine séquence, soustraire la réserve disponible et les gains garantis accessibles avant l’obstacle. Diviser le déficit par le rendement d’une prise, arrondi vers le haut. | Rejouer sans butin optionnel et avec une réserve basse. Éviter la récompense inaccessible avant son propre prérequis, les boucles de duplication et l’accumulation qui annule le risque. |

Exemple fictif du quai dans `assets/population.json` : maintenir deux couverts sur les approches et réserver du champ près de la grue. Deux à quatre palettes avec une armoire donnent trois à cinq accessoires. Un guetteur garde le débarcadère pendant une relève. Trois vigiles se succèdent pour deux actifs au maximum. Le refuge accueille le pilote et une trousse près de son armoire. Vérifier que la relève attend le départ de l’ancien vigile même si l’IA s’est bloquée.

## Décrire la scène

Exécuter `python scripts/population.py PLAN.json` depuis le dossier du skill. Ajouter `--json` pour relever les décomptes par rôle et famille, le pic d’ennemis actifs, les replis libres et les anomalies. Le code 0 indique un plan conforme aux règles déclarées, 1 des écarts et 2 des données invalides. Utiliser Python 3.9 ou plus récent. Adapter une copie de l’exemple en conservant les identifiants de scène dans le projet.

- Donner un `name`, une `unit`, un nombre `dimensions` de 2 ou 3, un `catalog` et un dictionnaire `zones`. Employer partout le même ordre d’axes. En 2D, utiliser le plan du jeu. En 3D, inclure la hauteur. Pour une map en tuiles, convertir aussi la taille des objets.
- Nommer chaque famille dans `catalog`. Définir son rôle `kind` parmi `prop`, `enemy`, `ally`, `resource`, ses dimensions totales `size` et les types de lieux autorisés `places`. Pour exiger un support ou un voisin, ajouter `near` avec `family` et `max_gap` entre les boîtes. Cet ancrage doit rester présent pendant toute la durée de l’objet.
- Décrire chaque zone dans son repère local. Renseigner `place`, `bounds` (limites), `spawn` (centre du joueur) et `body` (dimensions totales du gabarit à préserver). Une boîte est une paire de coins minimum et maximum, par exemple `[[0,0],[28,18]]`. Une empreinte utilise la boîte alignée sur les axes après rotation de l’objet. Le contact bord à bord est admis.
- Dans `budgets`, indiquer les intervalles entiers inclusifs `[minimum, maximum]` par rôle présent et, si nécessaire, par famille. Prévoir explicitement une borne basse pour détecter les absences. Employer `[0,0]` pour une exclusion. Chaque identifiant de placement compte une fois, même pour une apparition brève.
- Dans `items`, associer à chaque identifiant une `family` et un centre `at`. Déclarer éventuellement `active` avec deux secondes, début inclus et fin exclue. Sans intervalle, l’objet est permanent. Décrire une variante ou un état incompatible dans un plan distinct.
- Réserver dans `forbidden` des boîtes nommées où ne rien placer. Dans `routes`, nommer chaque itinéraire et préciser son `role` (`exit` ou `retreat`) et ses `boxes`. La première boîte contient le joueur au départ. Chaque chevauchement de boîtes consécutives doit accueillir son gabarit. Garder au moins une voie de sortie. Terminer chaque repli par une boîte distincte de celle du départ, sans chevaucher les autres arrivées de repli.
- Pour toute zone avec ennemis, donner dans `combat` le nombre simultané maximal `max_active`, la distance libre minimale `safe_gap` entre les empreintes des ennemis et du joueur au départ, ainsi que `min_retreats`. Calibrer la distance avec la vitesse d’approche, le délai de réaction et les portées. Pour le tir, inspecter aussi les lignes de vue et l’annonce du danger.

## Corriger puis éprouver

Examiner d’abord `SPAWN_BLOCKED`, `UNSAFE`, `NO_ACCESS`, `BLOCKED`, `DISCONNECTED` et les replis. Tester ensuite quantités, vagues, ancrages et cohérence des lieux. Déplacer une caisse qui empiète sur la sortie avant d’agrandir la carte. Si une zone manque d’identité, ajouter un usage identifiable à un groupe d’objets avant d’augmenter sa densité.

L’audit examine les boîtes et les plages de présence déclarées. Il réserve chaque route pour toute la période et traite chaque objet comme encombrant. Exclure les détails purement visuels sans volume ou les compter séparément dans la fiche. Pour des passages qui changent, contrôler chaque état. Les zones ne sont pas comparées entre elles. Vérifier leurs raccords dans le moteur, puis tester supports, visibilité, circulation de l’IA, cadence des attaques, équité des départs et performance sur la cible réelle.
