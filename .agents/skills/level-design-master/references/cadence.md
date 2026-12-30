# Vérifier une séquence de commandes d’arcade

Une commande peut être lisible sans qu’une main soit disponible à temps. Contrôler chaque profil avec les délais mesurés sur son dispositif. Cette analyse travaille sur les entrées de jeu et leurs signaux visuels. Pour le rythme général d’un niveau, voir le [relevé des décisions](rythme.md).

```sh
python scripts/rhythm.py assets/rhythm.json --json
```

Dans [l’atelier des lucioles](../assets/rhythm.json), le joueur doit maintenir le bouton central, armer le voyant ambre puis activer deux commandes ensemble. Le centre est accessible aux deux mains. L’ouvrir de la main droite laisse la gauche disponible pour le voyant. Les six commandes disposent encore d’une marge de 37 ms au clavier et de 25 ms à la manette dans les hypothèses de l’exemple.

## Préparer les gestes et les profils

- Dans chaque événement de `events`, indiquer un `id` unique, un `button`, l’instant cible `at_ms` et celui du signal `cue_ms`. Les instants sont des millisecondes entières depuis le début de l’essai. Classer les événements par cible croissante. Les commandes ayant exactement la même cible forment un accord à presser simultanément.
- `hold_ms` donne la durée pendant laquelle le bouton doit rester enfoncé, zéro pour une impulsion. `hand` impose éventuellement `left` ou `right` pour un geste latéralisé. La main et le bouton restent indisponibles pendant le maintien. Réenclencher le même bouton requiert au moins une milliseconde après le relâchement.
- Définir les tolérances `early_ms` et `late_ms` autour de la cible. Elles concernent le moment où le moteur reçoit la commande. Dans `profiles`, `display_ms` représente le délai d’affichage du signal, `reaction_ms` le temps de préparation, `input_ms` la transmission de l’appui et `jitter_ms` l’incertitude résiduelle en avance ou en retard.
- Pour chaque main utilisable dans `hands`, ordonner les `buttons` accessibles selon la disposition du dispositif. Après le relâchement, attendre `reset_ms` puis `step_ms` par intervalle entre les deux boutons dans la liste. Une main représente un seul contrôle indépendant à la fois. Ne sélectionner qu’une main pour essayer un mode à une main.

## Interpréter le calcul

Un accord ne peut commencer avant l’affichage du dernier signal augmenté du temps de réaction. L’instant physique de pression augmenté du délai d’entrée et de son incertitude doit rester à l’intérieur de la fenêtre. La recherche respecte l’ordre des groupes et essaie toutes les affectations de mains possibles. Pour chaque affectation, appuyer au premier instant disponible libère les commandes au plus tôt pour la suite. Les états identiques sont fusionnés. Le calcul cherche ensuite la plus grande incertitude supplémentaire supportée par toute la séquence.

`profiles` fournit les `assignments` avec le bouton, la main, l’appui physique `at_ms`, le relâchement `release_ms`, la réception nominale `received_ms` et la cible `target_ms`. `margin_ms` est la marge supplémentaire commune en plus de `jitter_ms`. Une marge nulle signale une séquence fragile. En cas d’échec, la liste donne un exemple du préfixe réussi. `blocked_at` identifie la première commande du groupe impossible.

| Signal | Essai de correction |
|---|---|
| `RHYTHM_CHORD` | Dissocier les boutons en doublon ou étaler un accord trop large. |
| `RHYTHM_SIDE` | Lever une contrainte de côté ou remapper un bouton inaccessible. |
| `RHYTHM_CUE` | Afficher le signal plus tôt et mesurer à nouveau le délai de bout en bout. |
| `RHYTHM_MARGIN` | Vérifier les variations de latence et la fenêtre admise sur le profil en défaut. |
| `RHYTHM_BUSY` | Examiner le maintien précédent, le déplacement de main et le temps minimal manquant. |

Pour reproduire le blocage, ajouter `"hand": "left"` à la première commande de l’exemple. La main gauche doit alors maintenir le centre quand le voyant ambre est demandé. Supprimer cette restriction ou proposer une disposition de boutons différente. Rejouer chaque profil après la modification.

Le modèle suppose des délais constants, une erreur bornée sur la réception, une durée de maintien fixe et un ordre strict entre groupes distincts. Il ne couvre ni les doigtés à plusieurs doigts indépendants d’une main ni les annulations d’animation. Relever ces règles dans le moteur. Traiter au plus 512 commandes et 16 profils par document. Une recherche interrompue par les limites de calcul renvoie le code 2. Découper uniquement après un repos qui réinitialise effectivement les contraintes des deux mains.
