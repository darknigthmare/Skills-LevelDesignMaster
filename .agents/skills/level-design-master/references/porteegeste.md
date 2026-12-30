# Tester un geste complet en VR ou en vue subjective

Le joueur voit la poignée et réussit à la saisir, puis perd la prise en fin de course. Relever le geste du début à la fin, les deux mains si nécessaire, en position assise puis debout. Tester les mêmes tâches avec les options d’accessibilité proposées par le jeu.

```sh
python scripts/reach.py assets/reach.json --json
```

Dans [la cabine des marées](../assets/reach.json), une main tourne la vanne bâbord pendant que l’autre retient la vanne tribord. Le loquet se lève ensuite d’une seule main. Le profil assis conserve environ 3,2 cm de portée à la position la plus éloignée du loquet.

## Construire le relevé

- Donner `name` et `unit`. Toutes les positions sont des triplets dans un même repère. Dans la cabine, X pointe vers la droite, Y vers le haut et Z vers le pupitre. Les dimensions sont fictives. Relever celles des avatars et des dispositifs pris en charge.
- Dans `profiles`, définir un profil par posture, préférence manuelle et mode de contrôle. Indiquer `radius` pour la sphère qui enveloppe chaque contrôleur, marge comprise. Dans `hands`, fournir `left`, `right` ou les deux. Chaque main a une épaule `shoulder`, un centre de contrôleur au repos `ready` et une distance utile `reach` entre les deux à extension maximale confortable. Calibrer cette distance dans le jeu.
- Décrire dans `blocks` les volumes fixes à éviter sous forme de deux coins extrêmes. Inclure rebords, vitres et accessoires voisins. Exclure la prise mobile elle-même du volume interdit. Une sphère qui touche un volume est considérée en contact.
- Dans `tasks`, regrouper les commandes simultanées d’une même action. Une ou deux prises de `grips` sont attendues. Pour chacune, `path` indique dans l’ordre les centres successifs du contrôleur, de la prise jusqu’au relâchement. Le premier segment part de `ready`. Fixer `side` à `left` ou `right` seulement si le jeu impose réellement ce côté.
- Pour deux mains, synchroniser les poses des deux chemins. Répéter une position pour représenter une main qui tient l’objet immobile. À chaque étape, les contrôleurs se déplacent linéairement entre les poses. Ajouter des points au milieu des rotations et des trajectoires courbes.

## Lire les corrections

Le contrôle essaie toutes les affectations autorisées pour chaque profil. Il vérifie la portée aux extrémités de chaque segment, la distance minimale du contrôleur aux obstacles sur tout le trajet et la séparation des deux contrôleurs au même instant. Parmi les affectations valides, il maximise la plus petite réserve de portée. Les résultats se trouvent dans `tasks` puis `profiles`.

En cas d’échec, proposer plusieurs translations dans `offsets`. Elles déplacent toutes les prises et leurs gestes ensemble, avec les obstacles et les épaules fixes. La plus courte translation convenant à tous les profils est retenue. Sinon, le contrôle essaie dans l’ordre les commandes de remplacement décrites dans `alternatives`, chacune étant un dictionnaire de prises complet. Pour représenter une option déjà intégrée au jeu et spécifique à un profil, tester cette configuration séparément.

1. Passer la dernière coordonnée du dernier point du loquet de 0,46 à 0,62 m. Le profil debout peut terminer le geste. Il manque environ 10,8 cm au profil assis.
2. Examiner `GESTURE_CHANGE`. Parmi les deux translations prévues, rapprocher la commande de 10 cm reste insuffisant. La proposition de 18 cm fonctionne pour les deux profils. Le diagnostic reste en échec tant que la correction n’est pas appliquée au niveau et vérifiée.
3. Enlever la main droite du profil assis. La tâche des vannes propose le sélecteur séquentiel. Tester que cet accès alternatif déclenche les mêmes changements de pression et de progression. Si aucun candidat commun ne convient, `NO_GESTURE` invite à revoir la prise ou à ajouter une autre commande.

Ce contrôle ne simule ni les coudes, ni la prise des doigts, ni la fatigue, ni les limites physiques de la zone de jeu. Il analyse chaque tâche depuis sa position de repos. Mesurer aussi la transition entre tâches et essayer les gestes avec le matériel visé. Vérifier la lisibilité et la visibilité séparément avec les [lignes de vue](visibilite.md). Limites de 16 profils, 100 tâches, 64 obstacles et 64 poses par prise. Pour un grand décor, le calcul borne le nombre de comparaisons et demande de séparer les postes.
