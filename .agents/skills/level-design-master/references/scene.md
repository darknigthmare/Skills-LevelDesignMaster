# Vérifier la scène réellement chargée

Le test sert à détecter une carte de démonstration encore chargée, un facteur d’échelle erroné, des marqueurs oubliés, des objets provisoires ou une seconde vague active en avance.

```sh
python scripts/scene.py assets/scene.json --json
```

## Faire deux relevés indépendants

Préparer les attendus depuis le plan approuvé. Utiliser `name`, `scene`, `phase`, `unit` et `dimensions` (2 ou 3). Chaque entrée de `anchors` donne le `role`, la position monde `at`, le booléen `active` attendu et éventuellement une `tolerance` qui remplace celle du document. Fixer la tolérance d’après la taille de l’objet et la liberté du placement. Les repères attendus restent obligatoires même au repos.

Dans `limits`, fixer par rôle les intervalles entiers `loaded` et `active`, bornes comprises. Compter les identifiants d’instances logiques. Une sentinelle articulée fait une sentinelle, quel que soit le nombre de maillages. Les éléments du pool hors de la zone doivent rester en dehors du relevé. Un objet chargé et désactivé contribue uniquement au premier compteur.

Après chargement, lire `capture` séparément depuis le moteur. Renseigner ses propres `scene`, `phase`, `unit`, `build`, `source` et `entities`. La source vaut `game` pour un relevé du moteur ou `synthetic` pour un exemple ou une simulation. Chaque instance fournit `id`, `role`, `at`, `active` et `placeholder`. Ne jamais fabriquer les positions à partir du plan attendu. Normaliser les pivots, la position de l’origine flottante et les unités. Les doublons sont signalés et restent comptés.

## Exemple d’adaptation JavaScript

Le [module de lecture](../scripts/capture.mjs) s’utilise en navigateur ou avec Node. Adapter les noms au moteur. Récupérer l’instantané dans un test ou un outil de développement du jeu. L’adaptateur ne lit aucun fichier et n’envoie rien.

```js
import { capture } from "./scripts/capture.mjs"
const rapport = capture(attendus, {
  scene: jeu.scene.id,
  phase: jeu.mission.phase,
  unit: jeu.monde.unite,
  build: jeu.version,
  source: "game"
}, jeu.instancesDuSecteur, objet => ({
  id: objet.instanceId,
  role: objet.roleNiveau,
  at: [objet.positionMonde.x, objet.positionMonde.z],
  active: objet.actifEnJeu,
  placeholder: objet.provisoire
}))
const json = JSON.stringify(rapport)
```

Avec Three.js, mettre à jour les matrices puis lire les positions monde. Avec Unity ou Godot, exporter le même JSON depuis le test de scène en utilisant les transformations globales. Inclure les instances désactivées pertinentes. Définir précisément ce que signifie actif pour le rôle étudié. Pour l’IA, distinguer une entité créée d’un ennemi capable de poursuivre.

## Interpréter le résultat

Dans [l’exemple](../assets/scene.json), activer `renfort` dans la capture provoque `SCENE_COUNT`. Multiplier les positions relevées par 0,1 déclenche `DISPLACED` et `SHRUNK`. Avec `min_span_pct`, le rapport compare la distance entre les deux repères les plus éloignés du plan à leur distance réelle. Une translation peut conserver cette étendue tout en faussant les positions. Un repère absent reste signalé. La distance entre deux points ne garantit aucun accès. Tester le chemin, les collisions, les déclencheurs et le rechargement du secteur.
