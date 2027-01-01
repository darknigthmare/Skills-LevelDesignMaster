# Démontrer la durée utile et vérifier une correction

## Commencer par le niveau réel

Pour un jeu existant, réutiliser son contrôleur, ses distances et les données de son moteur. Distinguer une première partie à l’aveugle, une tentative informée et le parcours le plus court. Décrire le résultat accessible à un joueur qui ignore tout le contenu secondaire. Ne jamais présenter la taille des décors, le temps d’auteur ou un objectif de production comme une durée observée.

| Si le doute concerne… | Relevé minimal | Contrôle |
| --- | --- | --- |
| Un niveau d’action 2D ou 3D qui se termine trop vite | Acquisition du saut, du grappin, des clefs et de chaque bonus de déplacement | [Rejouer les raccourcis](raccourcis.md) en conservant les charges entre deux secteurs. Repérer le premier objectif contourné. |
| Une course ou un monde ouvert | Trajet à pied, prise du véhicule, raccourcis, sortie du véhicule, attente de transfert | Comparer le minimum de jeu actif à l’arrivée la plus précoce. Contrôler aussi les [portes du circuit](portes.md). |
| Un FPS, une infiltration ou une arène | Échantillons de caméra et visibilités observées. Repères, obstacles, positions ennemies et couverts | [Analyser la pression](pression.md). Déplacer les groupes et les objets visibles ensemble au départ, puis réessayer les deux sens d’approche. |
| Un chantier ou un jeu de gestion | Horaires des constructions qui se recouvrent, décisions prises pendant les travaux | [Calculer les intervalles utiles](engagement.md) et le temps réellement bloqué. Rendre un choix possible pendant chaque attente subie. |
| Un jeu de cartes ou de stratégie | Même main, mêmes ressources et réponses adverses pour chaque variante | Vérifier les coûts et les conséquences de chaque coup légal. Signaler les réponses équivalentes ou dominées selon les critères retenus. |

Utiliser les données de son projet, conserver les seuils et versions et relancer exactement les contrôles concernés. Un parcours très compact peut être pertinent pour un duel ou un puzzle. Fixer la cible d’après le jeu. Une succession de longues lignes droites sans nouvelle lecture de l’espace ou du risque est à retravailler, même si les durées sont suffisantes.

## Reproduire les deux versions de la traversée

Le [prototype](../assets/voyage.json) matérialise les distances de la [mission Estuaire](expedition.md) avec quatre familles d’interventions. Le robot connaît leurs solutions. Il peut donc finir les étapes bien plus vite que le budget d’interaction prévu. La [révision suivante](../assets/traversee.json) ajoute une manœuvre par escale. Les vitesses, les étapes attendues et les seuils restent fixes. La vedette navigue à 3 m/s en croisière et à 5 m/s en pointe. Le parcours abrégé prend un détour si le gain de distance le justifie.

Depuis la racine du skill, avec Python 3.9 ou plus récent, lancer les commandes suivantes vers des fichiers neufs.

```sh
python scripts/voyage.py assets/voyage.json --html essai.html
python scripts/voyage.py assets/traversee.json --html traversee.html
python scripts/review.py assets/review-routes.json --html controles.html
```

Ouvrir chaque page de jeu. Dans **Banc d’essai**, choisir **Exporter les 8 essais**. Enregistrer les fichiers sous les noms `avant.json` et `apres.json` dans le dossier courant. Les [commandes du jeu](traversee.md) permettent aussi de faire son propre essai. Utiliser un [journal](journal.md) par version et conserver la provenance exacte.

```sh
python scripts/logbook.py assets/voyage.json avant.json
python scripts/logbook.py assets/traversee.json apres.json --sessions-dir chronos
python scripts/compare_voyages.py assets/voyage.json avant.json assets/traversee.json apres.json --html comparaison.html
```

Le premier contrôle retourne volontairement 1. Les deux suivants doivent retourner 0 sur l’exemple automatique. Le dossier `chronos` contient les lots pour [sessions.py](sessions.md). Le [comparateur](../scripts/compare_voyages.py) distingue les profils et les origines. Il refuse un changement de règles, de vitesses, d’escales principales ou de planchers. Un parcours plus court ou des échecs plus fréquents demandent une vérification. Il n’interdit pas aux concepteurs de conserver un raccourci de maîtrise intentionnel.

### Temps de jeu simulés

| Cible | Distance avant → après | Principal avant → après | Direct avant → après |
| --- | --- | --- | --- |
| 20 min | 1 725 → 3 635 m | 9 min 36 s → 20 min 13 s | 4 min 47 s → 11 min 09 s |
| 45 min | 4 323 → 8 173 m | 24 min 03 s → 45 min 27 s | 11 min 54 s → 24 min 44 s |
| 60 min | 5 607 → 10 782 m | 31 min 13 s → 59 min 58 s | 16 min 01 s → 33 min 16 s |
| 90 min | 8 478 → 16 203 m | 47 min 10 s → 90 min 05 s | 25 min 35 s → 51 min 20 s |

Les temps arrondis correspondent aux deux trajets témoins par format. Le profil de découverte automatique se déplace à vitesse de croisière en connaissant la route. Le profil direct minimise les mètres. Les deux ne modélisent ni le temps de compréhension d’une première partie ni les erreurs humaines. Les temps de navigation suivent les sections du chenal. La longueur indiquée est longitudinale et ne comprend pas les déplacements latéraux. Le chronomètre d’intervention du robot inclut la fenêtre du treuil, les autres résolutions sont instantanées.

Les versions sont des démonstrations de conception. Pour évaluer un jeu commercial, observer des premières parties, des abandons et des retours sur le niveau, puis vérifier les conséquences du choix de route et la variété de chaque nouvelle manœuvre. Un résultat sous le seuil doit conduire à un changement jouable. Éviter les détours forcés, les vagues identiques, les objectifs redondants et les temps d’attente ajoutés pour atteindre une durée.
