# Préparer les échanges de production

L’[adaptateur local](../scripts/partners.py) inventorie les entrées disponibles, prépare les besoins du projet et compare les scènes promises à la [maquette](maquette.md). Aucun outil trouvé n’est lancé. Les fichiers restent locaux. L’agent lit ensuite uniquement les guides utiles, vérifie leurs révisions et décide des actions autorisées dans le projet.

## Essayer sur le port

Depuis le dossier du skill, remplacer `chemin-du-jeu` par la racine du jeu et utiliser un nom de sortie libre. La [demande exemple](../assets/partners.json) laisse de côté la géographie et la fidélité à une référence externe.

```sh
python scripts/partners.py assets/partners.json assets/blockout.json --root chemin-du-jeu --contract contrat.json
```

Le résultat JSON contient `partners`, `contract`, `steps`, `unmapped_facts`, `witness`, `bypasses` et `issues`. Le code 0 indique une demande analysée, 1 un écart, 2 une entrée invalide ou un fichier indisponible. Le contrat est écrit seulement en l’absence d’alerte, sans remplacer de fichier existant. En Python, utiliser `partners.prepare(root, request, layout, transmission=None)` avec les dictionnaires déjà chargés et le plan brut de la maquette.

## Choisir les échanges utiles

Renseigner `name`, `engine` et `dimensions` parmi `2D`, `2.5D` et `3D`. Déclarer seulement les demandes utiles. Le choix dépend des usages, y compris les éléments 2D dans un jeu 3D.

| Partenaire | Clé et paramètres |
| --- | --- |
| Quest & Story Makers | `story` avec `trajet` ou transmission narrative. Comparer les passages promis et les sorties qui les évitent. |
| NextGen Contextual Tech | `tech` avec `cible`, `risque`, `controle` pour définir le test de performance. |
| Fidelity Followers | `reference` avec `source`, `preserver`, `libre`. Documenter les écarts et les contraintes visuelles. |
| Earth Centralisations | `geography` avec `zone`, `echelle` et `usage`. Réserver la géographie commune aux besoins de coordonnées, de cartes ou de terrain. |
| GameFactory-3A | `prototype` avec `moteur`, `genre`, `direction`, `entrees`, `boucle`, `perimetre` et `reussite`. |
| img2threejs | `object` avec `nom`, `dimensions`, `pieces`, `controle` et éventuellement `image`. Un autre moteur désactive la demande. L’absence de référence donne `needs_image`. |
| Sprite Forge | `sprites` avec `usage`, `echelle` et `type` parmi `generate2dsprite`, `generate2dmap`, `codeart2d` et `video2dsprite`. |

L’inventaire recherche uniquement les entrées connues sous `.agents/skills`, `.claude/skills` et `.ai-tools`. Il refuse les liens et jonctions dans ces chemins, les fichiers vides et ceux dépassant 256 Kio. Un fichier détecté indique uniquement un point d’entrée local. `missing` indique un partenaire sélectionné dont le pointeur reste à localiser. `inactive` indique une opération hors périmètre.

Dans `revisions`, associer si nécessaire les identifiants de `partners` aux SHA complets déclarés par le projet. Un pointeur sans révision explicite laisse `revision` à null. Les déclarations sont comparées aux références détectées. Une divergence produit `REVISION_CONFLICT`. Vérifier la révision réellement chargée avant toute utilisation. Ne jamais confondre une révision annoncée avec une validation distante.

## Transmettre une mission au niveau

Format contrôlé sur les interfaces [transmission.py](https://github.com/darknigthmare/Skills-Quest-StoryMakers/blob/40df03ff3596a5749611ea67158549d57d8ba8d0/.agents/skills/quest-story-makers/scripts/transmission.py) et [liaisons.py](https://github.com/darknigthmare/Skills-Quest-StoryMakers/blob/40df03ff3596a5749611ea67158549d57d8ba8d0/.agents/skills/quest-story-makers/scripts/liaisons.py). Utiliser un export comportant un besoin de niveau. Les demandes de technique, référence, prototype ou objet sont reprises si le projet ne les a pas renseignées explicitement.

```sh
python scripts/partners.py assets/partners.json assets/blockout.json --root chemin-du-jeu --transmission trajet.json --contract passages.json
```

1. Vérifier que `outils.level-design-master.demande.salles` énumère la scène initiale puis chaque destination des `etapes`. Déclarer les équivalences nécessaires dans `story.scene_rooms`. Plusieurs scènes peuvent se dérouler dans la même salle.
2. Relier les faits narratifs aux commandes permanentes par `story.fact_goals`. Un fait portant déjà le nom d’une commande est reconnu. Un fait sans correspondance reste dans `unmapped_facts`. Les émotions et informations narratives n’ouvrent aucune porte automatiquement.
3. Déclarer les commandes acquises avant le départ dans `story.acquired`. Le parcours doit atteindre la scène suivante en acquérant les commandes annoncées. Il peut traverser des pièces intermédiaires. Tout recul d’un état permanent déclenche `STORY_RESET`. Une étape inaccessible déclenche `STORY_BLOCKED`. Pour une tranche s’arrêtant avant la sortie, choisir `story.complete` à false.
4. Si `story.required_scenes` nomme une scène incontournable, le solveur recherche un chemin vers la sortie évitant la salle dans l’état exact demandé. `STORY_BYPASS` fournit le témoin dans `bypasses`. Pour une scène qui peut se rejouer à des moments différents, créer des identifiants distincts.
5. Le contrat contient `acquis` et `passages`. Chaque passage fournit `nom`, `salle`, `avec`, `sans` et `obligatoire`. Sans transmission, la fiche couvre les commandes requises et la sortie. Pour un contrôle croisé, passer le même plan de niveau et le contrat à `liaisons.py` dans l’environnement vérifié du partenaire.

La recherche est limitée à 50 000 états par trajet. Réduire les scénarios trop vastes. Les états sont monotones et les liaisons bidirectionnelles. Ce contrôle par salle complète le [test des verrous sur grille](chemin-verrouille.md). Vérifier ensuite les véritables gestes, dimensions, événements et temps de jeu.
