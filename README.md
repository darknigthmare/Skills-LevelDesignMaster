# Level Design Master

Un skill en français pour **Codex, Claude Code et les agents qui lisent SKILL.md**. Il aide à transformer une petite scène de démonstration en niveau complet. L’agent part du temps que le joueur doit passer à jouer, mesure ses déplacements et répartit les décisions dans l’espace.

> **« Agrandis ce niveau »** doit conduire l’agent à ouvrir la scène utilisée par le jeu, suivre le trajet le plus court, construire le parcours entier en volumes simples, essayer ses embranchements et vérifier le résultat.

[Instructions du skill](.agents/skills/level-design-master/SKILL.md) · [Fiche de niveau](.agents/skills/level-design-master/assets/brief.md) · [Protocole de test](.agents/skills/level-design-master/references/playtest.md)

## Choisir selon les actions du joueur

| Famille | Questions de conception |
| --- | --- |
| [FPS, TPS, 2D, 2.5D, 3D, VR, course, monde ouvert et arènes](.agents/skills/level-design-master/references/genres.md) | Où peut-on aller, à quelle vitesse, avec quelle visibilité et quel choix de trajet ? |
| [Builder, gestion, stratégie, survie, cartes, plateau et RPG](.agents/skills/level-design-master/references/systemes.md) | Quels emplacements et ressources permettent de progresser, de contrer ou de récupérer une erreur ? |
| [Rythme, arcade, hordes, boss, puzzles, récit et mini-jeux](.agents/skills/level-design-master/references/arcade.md) | Quel signal perçoit-on, quand faut-il réagir et combien de menaces faut-il traiter à la fois ? |
| [GPS, AR, vol, changement d’époque, foule, collection, pêche et hybrides](.agents/skills/level-design-master/references/hybrides.md) | Quelles règles et propriétés persistent lorsque la situation change ? |

L’[audit de population](.agents/skills/level-design-master/references/population.md) contrôle les fourchettes de quantités, emprises, voisinages, conflits, itinéraires et pics d’ennemis déclarés. Le [test économique](.agents/skills/level-design-master/references/economie.md) rejoue les choix d’une partie de cartes ou d’un chantier. Les quantités dépendent des usages, des contraintes et des tests du projet.

## Mettre à jour tous les projets liés

Modifier le [dossier canonique](.agents/skills/level-design-master/) puis publier la révision sur `main` après validation. Chaque jeu lié contient seulement [ce point d’entrée](distribution/level-design-master/SKILL.md) dans chacun des deux dossiers d’agents. La prochaine tâche qui active le skill demande à l’agent de résoudre `main` et de lire le guide et ses ressources à la même révision. Demander le SHA lu pour vérifier quelle version il utilise.

Cette liaison fonctionne quand l’agent accède à GitHub ou à Git et suit les instructions. Elle n’installe aucun service dans le jeu. Hors ligne, une copie connue ou les consignes minimales du renvoi restent utilisables. Conserver le nom du dépôt, la branche et le chemin du guide pour éviter de remplacer les renvois. Le texte de déclenchement local reste fixe, les évolutions de méthode et d’outils se font au centre.

## Essayer sur un projet

Depuis une copie de ce dépôt, indiquer le chemin d’un projet existant. Python 3.9 ou plus récent suffit, sans paquet supplémentaire. Sous Windows, `py -3` peut remplacer `python`.

```sh
python install.py "../mon-jeu" --dry-run
python install.py "../mon-jeu"
```

Par défaut, l’installateur pose les deux renvois. Ajouter `--agent codex` ou `--agent claude` pour limiter l’installation. Le mode `--mode snapshot` réserve une copie complète et fixe aux postes sans réseau. Si une installation différente existe, comparer les adaptations avant toute migration. L’installateur refuse de l’écraser.

| Agent | Emplacement dans le jeu | Invocation explicite |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/level-design-master/` | `$level-design-master` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/level-design-master/` | `/level-design-master` |
| Autre agent | Installer le [renvoi](distribution/level-design-master/) dans le répertoire de skills ou lui indiquer le fichier à lire | « Lis SKILL.md puis applique-le au niveau chargé par le jeu. » |

L’activation implicite dépend de la configuration de l’agent. Un éventuel skill `level-design` déjà présent dans le jeu est conservé.

## Demandes prêtes à utiliser

> $level-design-master Évalue les accessoires, les PNJ, les couverts, les ressources et les ennemis secteur par secteur. Justifie les quantités, simule la deuxième vague si la première survit, adapte les placements au lieu et rejoue les accès et les replis.

> /level-design-master Vérifie une ouverture normale et une mauvaise ouverture de mon builder ou de mon TCG. Explique les actions qui restent possibles, corrige les blocages involontaires et compare la simulation à une partie réelle si elle est disponible.

**Refondre une mission existante dans Codex**

> $level-design-master Ouvre la mission jouée depuis le menu. Tout est condensé autour du départ. Mesure la route rapide et le temps de jeu principal. Recompose la carte pour 25 à 35 minutes de découverte avec un trajet alternatif risqué et un retour qui change la situation. Implémente le parcours complet, teste la sauvegarde et compare avant et après. Conserve la vitesse du joueur.

**Élargir une région 2D dans Claude Code**

> /level-design-master Reprends cette région du metroidvania. Mesure les trajets en tuiles avec et sans dash. Montre un passage inaccessible, apprends la capacité dans un espace sûr, puis ouvre un retour qui transforme l’ancienne salle. Teste les chutes et les reprises des deux côtés.

Le [plan fictif du Carillon noyé](.agents/skills/level-design-master/assets/metroidvania.json) illustre ce cas. Le puits change d’état au retour. Une voie haute privilégie la maîtrise du dash, tandis que les bassins proposent une progression par manipulation.

**Préserver un lieu compact**

> Applique Level Design Master à ce puzzle VR assis. Garde le joueur au même endroit. Vérifie la portée des mains, la lisibilité des indices, la récupération après erreur et le temps nécessaire quand on connaît la solution.

## Exemple de diagnostic

Dans [Les vannes du port](.agents/skills/level-design-master/references/port.md), les trois commandes sont dans le même hangar et un accès direct au bac permet de les ignorer. La refonte donne un rôle à la rive, aux silos, à l’écluse et à la tour. Elle conserve une voie rapide par les toits. Les chiffres ci-dessous viennent de deux **plans fictifs**, sans chronométrage en moteur.

| Indicateur | Prototype | Refonte |
| --- | ---: | ---: |
| Parcours principal | 120 m | 1 440 m |
| Durée active principale | 3 min | 24 min |
| Fin la plus rapide | 10 s | 9 min 55 s |
| Objectifs obligatoires dans la même zone, au maximum | 3 | 1 |
| Temps passif principal | 60 s | 8 s |

Si les actions de la refonte prennent deux fois moins de temps, le parcours principal tombe à **16 minutes**. L’agent doit donc vérifier les durées des interactions en jeu. Les objectifs de cette mission sont ajustables. Le [puzzle VR](.agents/skills/level-design-master/assets/vr.json) peut, lui, tenir en quatre minutes à zéro mètre de déplacement.

## Reproduire les contrôles

Lancer les tests à la racine du dépôt. Les commandes suivantes utilisent ensuite les données d’exemple depuis le dossier du skill.

```sh
python -m unittest discover -s tests -v
cd .agents/skills/level-design-master
python scripts/audit.py assets/after.json
python scripts/audit.py assets/metroidvania.json
python scripts/audit.py assets/vr.json
python scripts/population.py assets/population.json
python scripts/economy.py assets/builder.json
python scripts/economy.py assets/cards.json
python scripts/playtests.py assets/after.json assets/runs.json
```

Pour observer un échec attendu, lancer `python scripts/audit.py assets/before.json`. Le code de sortie est 1. Ajouter `--json` aux commandes d’analyse pour obtenir le détail par segment ou par profil.

- [Audit du plan](.agents/skills/level-design-master/references/audit.md) — vérifier distances praticables, concentration, temps actifs, attentes, chemins, prérequis, sorties prématurées et blocages. Le résultat dépend du graphe fourni.
- [Analyse des parties](.agents/skills/level-design-master/references/playtest.md) — comparer des relevés distincts de découverte, traversée directe et exploration. Isoler les abandons, reprises et détours. Le fichier fourni contient des données de démonstration.

Le skill guide l’agent dans l’éditeur ou le code du jeu. Les outils Python examinent des données exportées ou décrites. La qualité finale demande une vérification des collisions, de l’orientation, des rencontres, du rythme et des performances dans le jeu.
