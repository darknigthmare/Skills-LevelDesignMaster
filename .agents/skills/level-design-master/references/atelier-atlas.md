# Atlas 02 · Les vingt améliorations

Partir d’une situation jouable et de la décision à améliorer. Le [corpus](corpus.md) permet de choisir des références. L’atelier propose de comparer deux variantes à partir de valeurs que l’équipe fournit. Aucun exemple numérique n’est extrait d’une session des jeux commerciaux.

## Huit façons de mieux exploiter les références

| N° | Amélioration | Utilisation concrète |
| --- | --- | --- |
| 01 | Vingt études supplémentaires | Étudier par exemple la carte à double usage dans **Neon White**, le retour au garage dans **Pacific Drive**, la portée en VR dans **Into the Radius** et la continuité d’un équipage dans **Void Crew**. |
| 02 | Réception documentée pour chaque jeu | Chaque fiche dispose de deux liens au minimum et d’au moins un retour de presse ou de joueur. Lire la note de version et la réserve éventuelle avant de reprendre une idée. |
| 03 | Huit diagnostics supplémentaires | Travailler les transitions, la verticalité, les détours, les boss, les prises à la main, les surfaces modifiables, la compréhension des indices et les convois. Chaque diagnostic rapproche deux cas. |
| 04 | Recherche par vocabulaire de genre | Essayer `open world`, `city builder` ou `deckbuilder`. Restreindre ensuite par famille ou type de source. |
| 05 | Comparaison de genres hybrides | Choisir **Croiser deux genres**. Avec le tir et les cartes, expliquer comment préserver un trajet de secours après dépense d’une ressource de combat. Les analogies hors diagnostic sont signalées. |
| 06 | Carnet transportable | Choisir **Au carnet**, puis comparer deux titres, exporter les identifiants en JSON ou les ajouter à une autre session. Un identifiant inconnu bloque tout l’import pour éviter une sélection tronquée. |
| 07 | Variantes rejouables | Copier A vers B, modifier un paramètre, préciser l’origine, exporter la paire et la réimporter. L’atelier recalcule chaque métrique à partir des entrées. |
| 08 | Consigne appuyée sur les mesures | Générer les instructions avec les données, le contexte, les hypothèses, les limites, les références et la piste pour B. Vérifier les conditions de jeu avant de décider. |

Les vingt nouveaux cas couvrent aussi **Inscryption**, **PowerWash Simulator**, **Hardspace: Shipbreaker**, **Splatoon 3**, **Against the Storm**, **TUNIC**, **A Short Hike**, **Chants of Sennaar**, **Rhythm Doctor**, **Unrailed!**, **Lethal Company**, **Strange Horticulture**, **WHAT THE GOLF?**, **The Talos Principle 2**, **Sifu** et **Viewfinder**. Chercher le nom dans l’atlas pour trouver la scène précise et ses sources.

## Douze comparaisons entre le témoin A et la variante B

| N° | Mesure | Question et données à saisir | Décision après l’essai |
| --- | --- | --- | --- |
| 09 | `duree` | Combien de secondes restent sur la route obligatoire après retrait des attentes et des alternatives exclusives ? | Corriger la route directe. Ajouter une décision avec conséquence avant d’allonger une liaison. |
| 10 | `cadence` | Entre deux décisions, le joueur a-t-il le temps de finir de lire ou d’agir ? Fournir les instants successifs, fin de scène et seuils du projet. | Examiner les paires serrées et les longs silences. Retenir les pauses qui ont un usage. |
| 11 | `stocks` | Combien de caisses par poste couvrent le délai de livraison ? Renseigner consommation, capacité, marge et places accessibles pour chaque poste. | Déplacer des emplacements vers les postes mal desservis, puis recontrôler les collisions et gestes. |
| 12 | `menaces` | Combien d’ennemis différents peuvent toucher le joueur en même temps ? Donner les intervalles réels par assaillant et le temps nécessaire pour récupérer. | Décaler les angles ou les déclenchements. Tester la fenêtre de respiration avec les attaques déjà parties. |
| 13 | `saut` | À la descente, les pieds rencontrent-ils la plateforme ? Donner vitesse horizontale, impulsion, gravité, hauteur relative et bords. | Vérifier les marges verticale et horizontale, puis tester le véritable contrôleur, les collisions et les aides au saut. |
| 14 | `freinage` | Le premier indice de virage précède-t-il le point limite de freinage ? Mesurer la visibilité, les vitesses, la réaction et la décélération dans le jeu. | Déplacer d’abord le repère et rejouer sur le même revêtement avec plusieurs trajectoires. |
| 15 | `portee` | Quelles prises sortent du rayon testé depuis le poste VR ? Donner les positions relatives en centimètres pour une posture et une main données. | Rapprocher les prises extrêmes. Contrôler ensuite les obstacles, l’orientation du poignet et la saisie de la bonne cible. |
| 16 | `atelier` | Le goulot vient-il de la production, du transport ou de la demande ? Fournir les trois débits sur le même produit et une durée. | Comparer les stocks au départ et à destination. Tester les files et le délai réel avec le [contrôle logistique](logistique.md). |
| 17 | `cartes` | Combien de décisions aboutissent à des états différents ? Pour chaque tour, comparer actions légales et issues distinctes. | Revoir la plus longue série de choix forcés. Distinguer une action obligatoire d’une impasse. |
| 18 | `rythme` | Les échecs viennent-ils d’un décalage constant ? Comparer les écarts signés en millisecondes avant et après correction. | Éviter de compter deux fois la latence. Refaire le test sur un autre dispositif avant d’élargir la fenêtre. |
| 19 | `equipage` | Quel rôle attend le plus longtemps sans pouvoir agir ? Renseigner durée, effectif et périodes utiles par rôle. | Traiter d’abord les rôles sans tâche et les attentes continues. La moyenne peut masquer un membre inactif. |
| 20 | `graines` | Sur un lot de cartes générées, quelles longueurs et quels échecs subsistent ? Saisir les distances dans un ordre stable, zéro en cas d’échec. | Rejouer les échecs et les cas extrêmes. La médiane exclut les échecs, le taux qui atteint la cible les conserve. |

## Exemple à reproduire dans le navigateur

Dans **Atelier A/B**, choisir **Réserves au poste de travail**. Trois postes demandent chacun douze unités par minute. La livraison arrive toutes les 75 secondes. Avec 20 % de marge, un poste demande 18 unités et deux caisses de dix. Les variantes disposent toutes deux de six places. La distribution `1 3 2` laisse une caisse sans place au premier poste. Avec `2 2 2`, le déficit local disparaît. Il reste à vérifier que les deux caisses tiennent réellement près de chaque poste et que le passage reste libre. Le modèle suppose des réserves propres à chaque poste.

Dans **Durée utile**, le témoin donne 225 secondes de jeu direct. Les durées alternatives ne se cumulent pas. Si l’objectif de 360 secondes est confirmé, les 135 secondes manquantes doivent correspondre à des décisions réelles. Un essai peut porter sur le choix d’un point de passage puis sur l’extraction sous des conditions modifiées. Chronométrer la version effectivement jouée. Une durée ajoutée dans une case de l’atelier ne prouve pas qu’elle existe dans le jeu.

Les barres sont mises à l’échelle par ligne en valeur absolue. La valeur signée et l’écart B moins A donnent le sens. Les taux s’expriment en pourcentage et leur différence en points. L’outil ne produit pas de note globale. Si plusieurs paramètres changent, l’interprétation causale reste à vérifier.

## Utilisation par les agents

Générer le fichier autonome avec Python. Les calculs JavaScript s’exécutent directement dans le navigateur. Pour les automatiser, utiliser le même [module](../scripts/atlas_lab.js) avec Node.js 18 ou plus récent, sans paquet supplémentaire.

```sh
python scripts/corpus.py --html atlas.html
python scripts/corpus.py --croiser cartes tirs --probleme choix --json
node scripts/atlas_lab.js --liste
node scripts/atlas_lab.js --exemple stocks
node scripts/atlas_lab.js paire.json
```

La commande `--exemple` écrit sur la sortie standard. Utiliser un fichier de travail UTF-8 neuf ou ouvrir la paire exportée depuis le navigateur. Voici un exemple fictif directement réutilisable dans `paire.json`.

```json
{
  "version": 1,
  "id": "duree",
  "source": "exemple",
  "contexte": "Traversée fictive du quai avec une bifurcation",
  "a": {"commun": [120,35,35,35], "routes": [0,45,95], "attente": 30, "cible": 360},
  "b": {"commun": [120,35,35,35], "routes": [135,150,180], "attente": 30, "cible": 360}
}
```

Le champ `source` accepte `exemple`, `estimation`, `simulation` ou `jeu`. L’origine est déclarée par l’auteur. Pour `jeu`, renseigner la scène, les versions et le protocole dans `contexte`. Comparer des conditions identiques. Ne pas mélanger des observations humaines et une simulation sous une même provenance. Travailler sur les données du projet autorisées et exclure les informations sensibles avant de transmettre une consigne.

Les séries acceptent jusqu’à mille valeurs. Le navigateur accepte point ou virgule décimale et sépare les valeurs par des espaces. En JSON, les nombres utilisent le point. Une entrée invalide bloque l’export des résultats. Les saisies valides restent en mémoire jusqu’à la fermeture de l’onglet. Importer une paire remplace le brouillon de cette mesure. Exporter le brouillon d’abord pour le conserver.

Le module renvoie les résultats de A et B, les écarts, les champs modifiés et les limites d’interprétation. Les modèles simplifiés servent à préparer un essai. Pour des graphes de parcours comportant plusieurs bifurcations dépendantes, poursuivre avec les [raccourcis](raccourcis.md). Pour les parties réellement jouées, conserver les [sessions](sessions.md) et les [traces](traces.md).
