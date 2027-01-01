# Piloter et mesurer une traversée

Depuis le dossier du skill, avec Python 3.9 ou supérieur, exporter les deux révisions dans des fichiers neufs. La commande refuse d’écraser un export existant.

```sh
python scripts/voyage.py assets/voyage.json --html essai.html
python scripts/voyage.py assets/traversee.json --html traversee.html
```

Ouvrir chaque HTML directement dans un navigateur récent. Il embarque le parcours, le jeu et les graphismes. Commencer par **essai.html**, la [maquette courte](../assets/voyage.json) qui fournit la mesure initiale. Garder son relevé avant de tester [la deuxième révision](../assets/traversee.json) avec ses opérations complémentaires. Les formats de 20, 45, 60 ou 90 minutes sont des objectifs de conception. La durée dépend du parcours joué.

## Faire une première sortie

1. Choisir **20 min**, puis **Nouvelle traversée** et **Choisir mon cap**. Pour le premier relevé, suivre la voie principale aux six escales, du brise-lames au bac.
2. La vedette avance seule. Utiliser les flèches gauche et droite, Q et D ou A et D. Au tactile, maintenir les flèches ou viser sur l’eau. Maintenir Maj ou **Turbo** pour accélérer. Anticiper le virage avant de remettre les gaz.
3. Passer entre les bouées turquoise en visant le losange. Un point manqué impose une nouvelle approche. Traverser les ouvertures des barrages et contourner les épaves. Un choc coûte un point de coque. À zéro, le remorquage ramène à la section précédente avec trois points. Les caisses jaunes réparent jusqu’à quatre points.
4. Terminer l’intervention pour valider l’escale. **Pause** ou Échap suspend la manœuvre. Reprendre sur place ou retourner à l’accueil. La sauvegarde locale, si disponible, retient les escales terminées pour cette version du parcours. Quitter en cours de secteur perd la manœuvre en cours.

| Intervention | Geste à essayer |
| --- | --- |
| Radio (`radio`) | Éteindre tous les signaux. Une pression inverse la case et ses voisines horizontales et verticales. |
| Treuil (`treuil`) | Appuyer sur Espace ou **Accrocher la ligne** quand le curseur traverse la bande verte. Réussir deux ou trois accroches. |
| Réseau (`reseau`) | Tourner les conduites. Relier le bord gauche de la première case au bord droit de la dernière. Le vert indique les cases alimentées. |
| Charge (`charge`) | Sélectionner des modules pour atteindre la somme exacte. Toucher de nouveau pour retirer un module. Essayer les contrepoids de la digue ouest sur le format de 60 minutes. |

**Montrer un geste** indique une case. **Ralentir le treuil** facilite l’accroche. Le relevé compte ces aides.

## Rejouer les chemins

Comparer la voie principale (`main`) au raccourci (`escape`) en vérifiant les mètres, la pression et les points de passage. Un sauvetage facultatif (`side:…`) est proposé juste après son escale de départ. Le réussir au treuil permet de choisir une voie supplémentaire (`unlock`) plus tard.

Sur 20 minutes, secourir le gardien après le brise-lames pour obtenir le passage protégé dans la galerie. Après l’atelier des turbines, libérer la plongeuse pour qu’elle intervienne au déversoir. Chronométrer le détour et l’accès obtenu ensemble. Une voie moins exposée peut coûter davantage de temps.

## Lire la mesure

- Entre deux escales, **Exporter le relevé** conserve les secteurs terminés comme essai interrompu. À l’arrivée, **Exporter mon relevé** produit le [journal de traversée](journal.md). Le journal sert à l’analyse. La reprise utilise la sauvegarde locale.
- Dans la maquette initiale, le jeu enregistré additionne navigation et interventions. Le trajet principal exclut les sauvetages facultatifs. Les pauses et les choix de cap restent hors compteur. Au-delà de 12 secondes sans geste pendant une intervention, le surplus passe dans `other_ms`. Cette convention peut sous-estimer une réflexion prolongée. Examiner aussi les reprises, impacts et aides.
- À l’accueil, **Banc d’essai** simule chaque format sur la voie principale puis sur un trajet court en distance. Le pilote connaît les passages et les solutions. Son résultat aide à repérer les secteurs écourtés. Confirmer avec des joueurs découvrant la carte.

## Piloter les opérations complémentaires

Sur la seconde révision, le manifeste `traversee.json` renvoie à la première configuration par `base` et possède un `build` distinct. Chaque entrée de `operations` ajoute une manœuvre à la fin de la voie choisie, avant l’intervention. Donner un `brief` court, une longueur `meters` de 100 à 3 000 m et un `mode`. Les annexes gardent leur longueur propre.

- **Radio**. Choisir la bande A ou B avec E ou le bouton Radio avant la ligne des bouées marquées. Une mauvaise bande impose une nouvelle approche.
- **Sonar**. Dans la brume, presser E ou Sonar pour éclairer le chenal pendant 2,5 s. Un nouvel écho est disponible après 4,5 s. La progression se poursuit entre les impulsions.
- **Escorte**. Préserver un passage pour le canot situé quatre mètres à tribord. Les contrôles de passage tiennent compte des deux coques.
- **Slalom**. Alterner les déports à gauche et à droite. Lire les obstacles en amont et relâcher le turbo si nécessaire.

La maquette courte permet de mesurer le coût réel des opérations au lieu de créditer d’avance `active_s`. Dans la seconde révision, `planned_s` vaut zéro pour les interventions des secteurs prolongés. Les contrôles ajoutent uniquement les gestes enregistrés à la navigation mesurée. Les deux versions gardent les mêmes objectifs par format. Voir la [comparaison reproductible](essais.md).

## Adapter le chenal au projet

Copier le manifeste initial et sa [mission](expedition.md) dans le projet. Adapter `mission` au chemin relatif du JSON et changer `build`. Prévoir dans `stations` une entrée par identifiant de séquence.

- Régler dans la mission `unit` à `m`, puis `speed` et `fast_speed` en m/s, de 0,5 à 40, dans cet ordre croissant ou égal. Chaque variante mesure de 40 à 6 000 m. La distance d’un détour inclut le retour.
- Dans le manifeste, `lateral_mps` règle la vitesse transversale de 0,5 à 40 m/s. `hull_m` est la **demi-largeur** de coque, de 0,3 à 5 m. Mesurer ces valeurs avec le contrôleur du projet.
- Pour chaque escale, renseigner `title`, `task`, `cargo` et le code `game` de l’intervention du tableau. Choisir `theme` parmi `phare`, `salines`, `usine`, `port`, `epaves` et `tunnel`. Conserver la graine entière `seed` pour reproduire une variante donnée. La pression de 0 à 5 influe sur les espacements, la largeur des passes et les interventions.

Avec `--json`, examiner `course.water`, ses sections `rows` et la trajectoire témoin `path`. À pleine vitesse, le calcul retranche la demi-largeur de coque de chaque côté des passes et vérifie le déplacement latéral possible entre sections. `CHANNEL_BLOCKED` indique l’escale, la variante et le premier mètre inaccessible. Corriger le tracé puis rejouer à pleine vitesse avec la caméra, l’inertie, les collisions et les commandes du jeu cible. Le modèle simplifié ne valide pas ces contraintes.
