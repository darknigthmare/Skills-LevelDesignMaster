# Trouver un passage entre les rondes

Dans une scène d’infiltration, un joueur peut parfois traverser chaque salle séparément et se retrouver bloqué à leur jonction. Relever les rondes sur une même horloge, puis chercher les heures de départ qui permettent de traverser **tout le parcours**. Répéter avec le personnage le plus lent, après une reprise et pour chaque état d’alerte reproductible.

Depuis le dossier du skill, utiliser Python 3.9 ou plus récent.

```sh
python scripts/patrols.py assets/patrols.json --json
```

## Rejouer le théâtre

Dans [le théâtre des automates](../assets/patrols.json), l’ouvreuse, le projecteur et le régisseur surveillent trois zones. Les départs entre 0 et 1 000 ms permettent de rejoindre la sortie. À 500 ms, le joueur bénéficie d’une marge de ±500 ms sans changer ses temps d’attente.

| Zone | Attente avant l’entrée | Entrée | Fin de traversée |
| --- | ---: | ---: | ---: |
| Vestibule | 0 ms | 500 ms | 2 000 ms |
| Scène | 2 000 ms | 4 000 ms | 5 500 ms |
| Sortie | 0 ms | 5 500 ms | 7 500 ms |

L’exemple compte 5 s de mouvement, 2 s d’attente au refuge et un départ à 0,5 s. Isoler ces durées dans le bilan de rythme. Observer si le joueur dispose d’un indice lui permettant de reconnaître sa fenêtre depuis l’abri.

**Variante négative.** Dans une copie du fichier, mettre `route[1].refuge_ms` à `0`. Chaque zone reste traversable individuellement, mais le dernier passage du vestibule finit à 2 500 ms dans le cycle utile. La scène reste surveillée jusqu’à 3 500 ms. Le résultat `PATROL_SYNC` signale la jonction impossible. Avec un refuge limité à 1 000 ms, un seul instant de départ convient et `PATROL_MARGIN` signale une tolérance nulle.

## Relever les données

Toutes les dates et durées sont des entiers en millisecondes. Définir l’instant zéro à la prise de contrôle ou à un événement de reprise identifiable.

| Champ | Mesure |
| --- | --- |
| `name`, `horizon_ms` | Nom de l’essai et fin du relevé. Toute la traversée doit se terminer dans cet horizon. |
| `min_margin_ms` | Tolérance symétrique demandée pour l’heure de départ. La choisir à partir de la précision observée chez les joueurs. |
| `route` | Étapes dans l’ordre imposé. Pour chacune, indiquer `zone` et `duration_ms` strictement positif. Une zone peut revenir plusieurs fois. |
| `refuge_ms` | Attente maximale facultative **avant** cette étape, à partir de la deuxième. Zéro par défaut. N’accorder ce temps que si le joueur peut s’arrêter à couvert. |
| `patrols` | Table nommée des PNJ et mécanismes. Donner `period_ms` pour un tour complet et éventuellement `offset_ms` pour retarder le cycle, entre zéro inclus et la période exclue. |
| `watch` | Par patrouille, table des zones surveillées et liste de plages `[début, fin]` dans un cycle. Le début est inclus et la fin exclue. Une ronde qui traverse la fin du cycle demande deux plages. |

La phase d’une patrouille au temps `t` vaut `(t - offset_ms) % period_ms`. Le cycle précédent peut donc couvrir le début du relevé. Une traversée occupe sa zone de l’entrée incluse jusqu’à la fin exclue. Quitter une zone à l’instant exact où la surveillance commence est permis. Une zone absente de toutes les tables est supposée libre. Vérifier cette hypothèse dans le moteur, notamment pendant l’animation de sortie du refuge.

## Lire les preuves

1. `sections` regroupe les observateurs et les plages locales `free_starts_ms`. Les résultats utilisent **deux bornes inclusives** pour les départs. Ainsi `[500, 500]` représente un seul instant.
2. En partant de la dernière zone, le calcul conserve les départs qui permettent d’atteindre la suite, avec l’attente autorisée à la jonction. `starts_ms` fournit toutes les plages initiales compatibles. `PATROL_BLOCK` identifie une étape privée de passage. `SHORT_HORIZON` indique que la marche seule dépasse la durée du relevé.
3. `robust_starts_ms` respecte la tolérance demandée. Pour chaque départ central, une même suite d’attentes doit fonctionner sur toute la plage de décalage. `max_margin_ms` est la meilleure tolérance possible. `solution` fournit un témoin à cette marge. Les deux valeurs sont `null` en l’absence de traversée complète.

Un décalage commun ne modélise ni les retards indépendants en cours de route ni les rondes réactives. Chronométrer les traversées réellement praticables, fractionner les longues zones aux changements de visibilité et essayer plusieurs scénarios de réaction. Une fenêtre étroite peut justifier un signal plus clair, un refuge ou un déphasage de ronde. Confirmer chaque changement avec un joueur découvrant le niveau.

Limites de calcul de 24 h, 128 étapes, 128 patrouilles, 128 plages par zone et par patrouille, 40 000 plages cycliques estimées et 160 000 plages propagées par résolution. Le code 0 valide les critères du modèle, le code 1 signale un écart et le code 2 refuse une entrée invalide ou trop grande.
