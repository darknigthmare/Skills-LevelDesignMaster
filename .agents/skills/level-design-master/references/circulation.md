# Détecter les croisements entre deux images

Un véhicule peut traverser le joueur entre deux images alors que chaque capture semble libre. Tracer les centres de collision pendant la même séquence, dans le même repère. Pour le joueur, tester une traversée directe, un arrêt au milieu du passage, l’arrivée depuis l’autre rive et la sortie d’une interaction.

```sh
python scripts/traffic.py assets/traffic.json --json
```

Le [quai de tri](../assets/traffic.json) rassemble un joueur, un chariot, une vigie et un docker. Le chariot démarre à 1 600 ms. Le plus petit écart entre les enveloppes du joueur et du chariot vaut 0,423 m à 2 300 ms. La marge de 0,15 m choisie pour ce passage est respectée.

## Relever les mouvements

- Donner `name`, `unit` et `dimensions`. Choisir 2 pour une vue de dessus ou une coupe, 3 pour des couloirs superposés ou un déplacement dans l’espace. `clearance` est la distance supplémentaire à conserver entre les bords. La choisir selon la vitesse, le jeu de caméra et le dégagement nécessaire à la commande.
- Créer une entrée de `actors` pour chaque instance. `kind` décrit son rôle. `radius` donne le rayon du disque ou de la sphère qui enveloppe le volume à préserver. Pour un chariot long ou articulé, vérifier ensuite le volume tourné et le débattement de sa charge avec le moteur.
- `start_ms` est l’instant du départ sur l’horloge commune. Les points `path` sont de la forme `[temps_relatif_ms, x, y]` ou `[temps_relatif_ms, x, y, z]`. Partir de zéro et augmenter strictement le temps entier. Pour une pause, répéter la position à un instant ultérieur. Conserver les virages et isoler les téléportations.
- Sans `present_ms`, l’instance existe uniquement du premier au dernier point, bornes incluses. Si elle reste en place avant de partir ou après l’arrivée, préciser `present_ms` sous la forme `[début_absolu_ms, fin_absolue_ms]`. Elle attend alors au premier ou au dernier point. Inclure tous les départs admissibles et leurs arrivées dans cette période.
- `starts_ms` énumère uniquement les autres départs réalisables sur l’horloge commune. Laisser cette liste vide sur tout personnage dont l’horaire est imposé. Ne jamais supposer que le joueur attendra pour laisser passer un PNJ. Limiter les décalages au délai acceptable pour la scène.

## Reproduire et corriger

Passer `actors.chariot.start_ms` à 1 000. À 2 000 ms, les centres se rencontrent entre les deux relevés. Un départ à 1 250 ms reste trop proche. Le premier décalage valide est de +600 ms. Tester le nouveau départ sur une copie de la scène, vérifier le chargement du quai, la suite du trajet et le départ du docker. Enregistrer de nouveaux relevés si l’IA réagit au joueur.

Le calcul interpole linéairement les déplacements. Sur chaque intervalle de présence partagé, il cherche l’instant où la distance relative est minimale. Il garde la paire la plus proche et un témoin par paire en défaut, avec l’heure et les positions. Un écart négatif déclenche `TRAFFIC_COLLISION`. Une marge insuffisante sans chevauchement déclenche `TRAFFIC_GAP`. Le contact bord à bord passe si le dégagement demandé vaut zéro, avec une tolérance numérique de 0,00000001 unité.

Le modèle essaie de changer un seul départ, par amplitude croissante. En cas d’égalité, il ordonne par identifiant puis par heure. À chaque essai, il recalcule toutes les paires et écarte les corrections qui créent un autre conflit. `TRAFFIC_UNRESOLVED` invite à revoir l’itinéraire ou les créneaux. Le diagnostic reste en défaut tant que la proposition n’est pas appliquée et rejouée.

Une absence de présence simultanée ne valide aucun croisement. Ces calculs n’évaluent ni les murs, ni les rotations, ni les décisions d’évitement dynamiques. Compléter avec les [gabarits](gabarits.md), le [placement](implantation.md) et les collisions du moteur. Limites de 150 acteurs, 10 000 points par trajet, 64 départs proposés par acteur et deux millions de comparaisons potentielles de segments selon la borne calculée par le script.
