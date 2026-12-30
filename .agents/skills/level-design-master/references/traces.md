# Comparer les passages en jeu au graphe prévu

À utiliser pour localiser une fin trop courte, vérifier les reprises et repérer une traversée absente du plan. Garder `scripts/audit.py` et `scripts/traces.py` ensemble. Depuis le dossier du skill, lancer avec Python 3.9 ou plus récent.

```sh
python scripts/traces.py assets/after.json assets/traces.json --json
```

[La capture fournie](../assets/traces.json) est **fictive**. Sur [le plan du port](../assets/after.json), une première tentative rétablit le courant. Le joueur recharge la vigie avant cet objectif et doit donc rétablir le courant de nouveau. La capture totalise 1 853 s, dont 28 s hors jeu, 385 s de progression perdue et 1 440 s de progression conservée. Le chemin le plus rapide du modèle vaut 595 s.

## Instrumenter une partie

Prendre un fichier par version du jeu et du plan. Donner à `plan` le nom exact du plan analysé, à `build` une version du jeu identifiant la scène et à `source` la valeur `game` pour une capture instrumentée ou `synthetic` pour un scénario de test. Chaque partie de `runs` contient un `id` anonyme unique et une liste `events` non vide.

Le premier événement est un `node` à 0 s. Mesurer `at_s` en secondes relatives avec une horloge monotone qui continue pendant les pauses et chargements. Conserver l’ordre d’émission à temps égal. Ne jamais remettre le compteur à zéro lors d’une reprise. Unir les périodes de menu, de chargement et d’attente passive qui se chevauchent avant de les enregistrer.

| Événement `type` | Champs en plus de `type` et `at_s` | Moment de capture |
| --- | --- | --- |
| `node` | `node` | Enregistrer le départ, puis chaque lieu franchi. Pour un objectif, attendre la validation de son effet. Pour la sortie, attendre la confirmation de fin dans le jeu. |
| `pause` | Aucun | L’action du joueur s’interrompt. |
| `resume` | Aucun | L’action reprend. C’est le seul événement accepté pendant une pause. |
| `save` | `slot` | La sauvegarde est écrite. Une nouvelle sauvegarde de même nom remplace la précédente. |
| `reload` | `slot`, `node`, `milestones` | Après restauration, relever le dernier lieu validé et les jalons réellement actifs. Émettre après `resume`, sans ajouter de `node` pour cette téléportation. |

Les jalons suivis sont tous les lieux marqués `objective` et tous ceux cités dans les listes `needs` du plan. Extraire `milestones` des états du jeu restaurés. Comparer à l’état mémorisé par le script permet de détecter une clé conservée ou perdue à tort. Les emplacements de sauvegarde sont indépendants et propres à la partie. Si possible, faire les sauvegardes juste après un lieu validé pour faciliter le rapprochement.

Exemple JavaScript pour le port, à brancher sur les événements du moteur. Créer l’objet quand le joueur prend le contrôle et le conserver pendant les changements de scène. Chaque appel à `emit` correspond à une notification du jeu.

```js
function beginRun(id, startNode) {
  const events = [{type: "node", at_s: 0, node: startNode}];
  const start = performance.now();
  function emit(type, data = {}) {
    events.push({...data, type, at_s: (performance.now() - start) / 1000});
  }
  return {run: {id, events}, emit};
}
const {run, emit} = beginRun("essai-04", "quai");
const capture = {
  plan: "Les vannes du port • révision",
  build: "port-04",
  source: "game",
  runs: [run]
};
// Relier au franchissement de la vigie       emit("node", {node: "vigie"})
// À l’écriture effective du point de reprise emit("save", {slot: "phare"})
// En début puis en fin de chargement         emit("pause") puis emit("resume")
// Après lecture des états restaurés          emit("reload", {slot, node, milestones})
// À la fin de la partie, exporter JSON.stringify(capture)
```

Déclencher une seule fois par franchissement. Un passage devant une console sans activation et sa mise en service exigent deux lieux distincts dans le graphe s’il faut les distinguer. Ne pas supprimer un détour du relevé pour le faire correspondre au plan.

## Interpréter le rapport

L’API `analyze(plan, traces)` renvoie `name`, `build`, `source`, `status`, `issues`, `runs`, `rush_s`, `completed` et `verified`. Les compteurs distinguent les sorties observées des sorties sans anomalie de trace. Une liaison inconnue empêche toujours la vérification, même dans une tentative annulée. La source est déclarative. Un essai synthétique conforme ne constitue aucune preuve de partie réelle.

- `elapsed_s` couvre le temps du départ au dernier événement. `active_s` inclut les essais perdus. `pause_s` couvre tout ce qui a été explicitement suspendu.
- `progress_s` conserve le temps actif de la branche finale, détours compris. `replay_s` indique le temps actif annulé par les reprises. Ce décompte inclut les échecs au milieu d’un segment.
- `segments` donne les transitions observées, leur heure d’arrivée, le temps actif, l’estimation rapide et `retained` pour reconnaître la branche finale. `reloads` permet de rapprocher chaque reprise de son emplacement. Une reprise incohérente laisse la durée de progression, le temps perdu et la sélection des segments à `null` tant que la branche demeure incertaine.
- L’estimation rapide de chaque segment reprend la distance divisée par la vitesse rapide puis ajoute `rush_play_s`. Le script compare le temps actif avec une tolérance de 1 ms. Les attentes `wait_s` doivent être suspendues à la capture. Le script ne les retire pas une seconde fois.

Chaque anomalie fournit un `code` et un `detail` avec identifiant de partie et instant du relevé.

| Codes | Vérification |
| --- | --- |
| `BAD_START`, `UNFINISHED` | Vérifier le point d’entrée et le dernier déclencheur. Une capture incomplète peut correspondre à un abandon ou à une perte de mesures. |
| `UNKNOWN_NODE`, `UNKNOWN_EDGE` | Rejouer le trajet entre les deux lieux. Chercher un passage imprévu, un déclencheur absent ou une scène d’une autre version. Un segment inconnu a une estimation rapide à `null`. |
| `MISSING_NEEDS`, `MISSED_OBJECTIVE`, `NO_MODEL_EXIT` | Examiner les conditions réellement appliquées par la porte et la fin. Contrôler ensuite le signal d’accomplissement des objectifs. |
| `FAST_EDGE`, `FAST_RUN`, `RUSH` | Distinguer une liaison plus rapide que prévu, un trajet plus rapide que le meilleur temps du modèle et une durée sous le seuil du projet. Vérifier les raccourcis, gains de vitesse, interruptions et hypothèses de durée des actions. |
| `UNKNOWN_SAVE`, `RESTORE` | Vérifier l’écriture, l’emplacement chargé et les jalons réellement restaurés. Le script poursuit depuis les données observées et signale l’incertitude. |

Le code 0 correspond à `within_model`, le code 1 à `review`, le code 2 à une entrée invalide ou illisible. Le contrôle porte uniquement sur les transitions relevées. Exécuter aussi l’audit du graphe pour ses autres chemins et mesurer séparément découverte, exploration facultative et essais directs dans les tests de jeu.
