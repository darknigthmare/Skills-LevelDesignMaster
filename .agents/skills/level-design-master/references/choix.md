# Peut-on encore gagner après ce choix ?

Utiliser ce test sur une petite étape de progression à règles discrètes, par exemple les trois premières constructions d’une colonie ou une fenêtre de riposte dans un duel de cartes. Enregistrer les règles de la version et de la difficulté étudiées. Depuis le dossier du skill, avec Python 3.9 ou supérieur, lancer les deux exemples fictifs.

```sh
python scripts/choices.py assets/choices.json --json
python scripts/choices.py assets/builder.json
```

## Lire deux parties possibles

Dans le duel, **parer** ouvre deux réponses adverses. Une frappe laisse trois points de mana, une feinte en laisse deux. Dans les deux cas, le joueur peut riposter pour deux. **Encaisser** entraîne une défaite explicite. Le test accepte cette erreur volontaire puisque le duel se termine et qu’une stratégie gagnante existe.

Dans une copie du duel, augmenter à trois le coût en mana de la riposte. La frappe permet encore de gagner. Après une feinte, le joueur ne peut plus rien faire. Rejouer ce cas dans le jeu. Si la règle prévoit une fin de tour, une défaite ou une pioche, ajouter cette transition au modèle. Sinon, proposer une solution au joueur, puis retester les deux réponses.

Dans la colonie, la séquence de référence réussit. Le test explore aussi **construire la maison en premier**. Il ne reste que deux bois, aucun moyen de produire et aucune fin. Le rapport signale cette impasse même si commencer par la scierie garantit la victoire. Essayer de rendre la maison démontable en ajoutant cette entrée au dictionnaire `actions`.

```json
{
  "demonter": {"cost": {"maisons": 1}, "gain": {"terrains": 1, "bois": 4}}
}
```

L’impasse disparaît dans ce modèle. En jeu, vérifier le prix réel du remboursement, la compréhension de cette option et la disponibilité des terrains. Tester aussi le démontage répété pour écarter une production infinie.

## Décrire les règles

Reprendre le [format économique](economie.md) avec `source` fixé à `design`. Renseigner `name`, `initial`, `actions` et `goal`. Les plafonds `limits` restent facultatifs. Déclarer toutes les ressources en entiers, y compris les jetons de phase et les cartes déjà dépensées si leur présence change les règles. La section `sequence` est facultative. Si elle existe, ses noms sont vérifiés et l’exploration reste libre. Pour comparer une trace, utiliser séparément `economy.py` avec son propre format.

| Champ facultatif | Effet |
| --- | --- |
| `events` | Liste sans doublons de noms d’actions déclenchées automatiquement, par l’adversaire ou par le hasard. Toutes les autres actions appartiennent au joueur. Par défaut, le joueur contrôle tout. |
| `loss` | Seuils minimaux positifs de défaite, tous requis ensemble, comme pour `goal`. Pour regrouper plusieurs causes, leur faire produire le même jeton de défaite. |
| `max_states` | Nombre maximal de stocks distincts, départ inclus. Par défaut 10 000, réglable de 1 à 50 000. |

À chaque état, appliquer ces règles dans l’ordre.

1. Arrêter la branche dès que tous les seuils de victoire ou tous ceux de défaite sont atteints. Atteindre les deux simultanément invalide le modèle.
2. Examiner les événements. Si un ou plusieurs sont légaux, en appliquer exactement un, explorer chaque possibilité et recommencer à la première étape. Le joueur ne peut pas interrompre cette résolution. Consommer un jeton de phase pour rendre la main au bon moment.
3. Sinon, explorer chaque action légale du joueur. Comme dans `economy.py`, tester `needs` et `cost` avant le paiement. Tout dépassement de plafond après les gains rend l’action illégale. Une absence totale d’actions hors fin de partie constitue une impasse.

Le même stock représente toujours la même situation. Encoder tout ce qui influence les décisions futures, notamment les tours restants, les cartes de la main, la réserve de pioche et les délais de production. Si le jeu autorise une attente, lui donner un effet mesurable. Borner les ressources selon les règles réelles. Un plafond arbitraire peut supprimer une action valide.

## Interpréter le rapport

L’exploration en largeur conserve un chemin court vers chaque stock. La propagation depuis les fins de partie calcule les possibilités de retour vers une fin. `possible` demande une suite favorable. `guaranteed` demande une stratégie qui gagne en un nombre fini d’actions contre **toutes** les réponses modélisées. Le joueur peut adapter ses décisions au stock visible. Un événement capable de boucler indéfiniment peut empêcher cette garantie, même si une sortie existe.

- `solution`, `defeat` et `trap` donnent une suite d’actions et le stock final du témoin trouvé. Une solution illustre une branche favorable. Elle ne décrit pas la stratégie entière.
- `initial_turn` indique qui agit au départ, avec les valeurs `player`, `event`, `terminal` ou `blocked`. Pour chaque transition initiale, `first_moves` indique ensuite `possible`, `guaranteed` et `can_end`. Ce dernier signifie qu’au moins une suite atteint une victoire ou une défaite.
- `trap_states` compte tous les états depuis lesquels aucune fin n’est accessible, y compris ceux menant uniquement à un blocage. Le témoin privilégie un état sans action (`no_action`) ou indique une région sans fin accessible (`no_terminal_reachable`).
- `states` compte les stocks découverts. `evaluations` compte les tests de légalité, même refusés.

| Signal | Interprétation et contrôle |
| --- | --- |
| `UNWINNABLE` | Aucun chemin ne gagne. Contrôler les ressources initiales, les coûts et les transitions absentes. |
| `NO_GUARANTEE` | Une victoire existe, mais dépend des événements. Examiner les réponses adverses et les tirages défavorables. Ce risque peut être intentionnel. |
| `TRAP` | Un choix ou un événement mène à un état sans fin accessible. Rejouer le témoin et rechercher un recours ou une défaite explicite. |
| `SEARCH_LIMIT` | Ajouter un état dépasserait `max_states` ou une évaluation dépasserait le plafond fixe de 300 000. Réduire le périmètre à une phase cohérente et relancer. |

Le code de sortie 0 (`within_model`) signifie que le modèle complet admet une stratégie gagnante sans impasse accessible. Le code 1 indique des points à vérifier (`review`) ou une exploration partielle (`incomplete`). Dans ce dernier cas, `complete` vaut `false`, les diagnostics globaux restent suspendus et seule une victoire déjà vérifiée permet d’affirmer `possible=true`. Les valeurs inconnues valent `null` ou sont omises. Le code 2 signale une entrée invalide.

Ce modèle suppose que le joueur observe toutes les ressources. Il ne mesure ni les chances de tirage, ni la difficulté humaine, ni la durée de jeu. Pour les informations cachées, le placement, les fenêtres de réaction et le rythme, compléter avec des essais dans le moteur.
