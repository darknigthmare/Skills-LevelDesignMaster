# Détecter, corriger et rejouer

## Partir du terrain

Mesurer la vitesse, le temps des interactions, l’angle de caméra et les raccourcis en jeu. Reporter les objectifs et les portes dans la [maquette](maquette.md). Ne jamais réécrire les contraintes de réussite dans une proposition de correction.

Depuis le dossier du skill, exécuter au choix les commandes suivantes. Le premier essai affiche une proposition sans écrire. Le deuxième crée une copie neuve de la maquette. Le troisième vérifie cette copie indépendamment. Le JSON complet du premier essai est disponible avec `--json`.

```sh
python scripts/director.py assets/director.json
python scripts/director.py assets/director.json --output port-corrige.json
python scripts/blockout.py port-corrige.json
```

Le [manifeste](../assets/director.json) désigne le fichier `layout` à côté de lui, les [réglages des joueurs](../assets/bot-settings.json) et une politique `policy` fixée avant les essais. Pour le jeu, copier ces entrées dans le projet et indiquer les chemins des JSON relatifs au manifeste. Les chemins absolus, les sorties de dossier et les références distantes sont refusés.

## Quatre comportements

- **Expert** cherche la sortie la plus rapide avec la vitesse et les interactions du profil rapide. Une sortie même plus lente qui évite une obligation reste une alerte de la maquette.
- **Discret** tente un parcours sans entrer dans les cases surveillées, selon les positions et champs de vision déclarés.
- **Collection** tente d’acquérir toutes les commandes, même celles qui sont facultatives.
- **Découverte** explore à distance limitée. `radius` est une profondeur de recherche de 1 à 16 pas accessibles, sans traverser les verrous fermés. Une carte `map_board` dévoile la géométrie locale en entrant dans la pièce. L’agent mémorise les portes observées, revient une fois la condition remplie et départage les directions selon la graine. Ce comportement approxime la connaissance du plan. Tester la lisibilité réelle du panneau avec la caméra du jeu.

Chaque trajectoire est rejouée pas à pas. Vérifier les obstacles, la position des commandes, l’ouverture des portes, les objectifs requis, le temps et l’exposition. Les sessions portent la source `bot`. Les résultats d’ensemble sont synthétiques. La simulation ne joue ni les combats ni la physique du moteur.

Pour un audit indépendant, passer à `python scripts/agentsim.py essai.json --json` un objet dont `layout` contient le plan et `config` les réglages, sans référence de fichier. Dans une [revue](revue.md), on peut réutiliser directement la maquette du cas.

## Choisir une intervention

- `seeds` contient de 1 à 24 entiers distincts. `max_steps` limite chaque trajet à 10 000 pas au plus. La découverte s’arrête aussi après un million de positions examinées par tentative. Un calcul incomplet suspend la correction.
- Régler `min_finish_pct`, `max_repeat_pct`, éventuellement `min_speedrun_ms` et `max_discovery_steps`. Le taux de réussite porte sur les découvertes avec toutes les obligations. La médiane ne prend que ces réussites. Les maxima de répétition et de longueur incluent les échecs. Examiner les traces abandonnées avant de conclure.
- Définir de 1 à 5 lots `edits`, chacun avec un `id`, un `cost` entier strictement positif et une seule intervention. Fixer `budget` en unités de travail comparables. Les lots ne doivent pas se disputer la même modification.
- `{"id":"Accueil","cost":2,"boards":["cabine","tri"]}` ajoute les deux plans. `{"id":"Sas","cost":1,"lock":{"a":"vannes","b":"sas","key":"Vanne"}}` ajoute une condition à une liaison existante. `{"id":"Commande","cost":3,"move":{"key":"Treuil","room":"grue","at":[11,3]}}` essaie un emplacement en cases locales. Un support occupé ou inaccessible peut invalider cet essai. Renseigner les emplacements et les contrôles que le projet autorise.

Le directeur essaie les sous-ensembles par coût croissant, puis par nombre de lots et identifiant. Il retient le premier qui passe tous les contrôles. Il rejette aussi la perte ou le raccourcissement d’un trajet existant, ou une variation du nombre de props et d’ennemis. Il reconstruit le résultat intégralement avant de le rendre. La solution est minimale pour ces lots et ces contraintes seulement.

Réserver une liste distincte `validation_seeds` dans la politique. Elle évalue une seule fois la proposition retenue et l’original, hors sélection. Un échec bloque l’export. Ne pas réutiliser les mêmes essais comme preuve indépendante après avoir adapté le plan à leurs erreurs. Aucun tirage fini ne garantit le comportement sur tous les niveaux.

## Livrer sans perte

La copie par `--output` est le chemin normal. Sur un plan source JSON local autorisé, `--apply` applique une proposition vérifiée après sauvegarde exclusive en `.json.bak`, relecture puis remplacement atomique du plan. Arrêter les éditions concurrentes. Si la sauvegarde existe déjà, traiter la version existante avant toute nouvelle application. Pour revenir en arrière, comparer puis restaurer le contenu de la sauvegarde. Aucun de ces modes ne modifie les scènes natives du moteur.

Le code 0 confirme les contrôles du modèle. Le code 1 avec `NO_REPAIR`, `VALIDATION_FAILED` ou `INCOMPLETE` laisse la source intacte. Le code 2 signale une entrée ou écriture invalide. Inspecter `before.issues`, `trials` et `validation`. Si le mandat porte sur le jeu, reproduire le changement retenu dans sa vraie scène, relancer les tests de chargement, contrôler les temps et observer des découvertes humaines. Conserver les résultats initiaux et finaux avec la révision du jeu.
