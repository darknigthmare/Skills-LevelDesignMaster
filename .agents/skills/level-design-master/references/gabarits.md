# Vérifier la circulation 3D dans les deux sens

Contrôler l’accès à une porte, une cage d’escalier, un tunnel ou une rampe avec les gabarits réellement utilisés. Inclure les alliés et les variantes encombrantes, notamment une charge récupérée pendant la mission. Vérifier la possibilité d’adopter la bonne posture **avant** chaque passage étroit.

Depuis le dossier du skill, exécuter avec Python 3.9 ou plus récent.

```sh
python scripts/clearance.py assets/clearance.json
python scripts/clearance.py assets/clearance.json --json
```

## Reproduire un cas réel de conception

Dans [le déversoir fictif](../assets/clearance.json), le chemin parcourt 12 m en projection horizontale. Le premier escalier comporte dix marches de 18 cm avec un giron de 30 cm. La conduite impose de se baisser. La rampe à 11,31° impose de se relever pour ce contrôleur. La meilleure séquence demande deux changements de posture dans chaque sens, avec une marge résiduelle de 10 cm au point le plus contraint.

- Passer la hauteur du plafond de la conduite à 1,19 m. Il manque 1 cm pour le gabarit bas avec sa marge. Contrôler la présence de câbles ou d’un seuil oublié.
- Interdire `change` au palier en le passant à `false`. Chacune des sections peut être traversée dans une posture appropriée, mais le joueur qui vient de gravir les marches ne peut plus se baisser à temps.
- Restreindre `allowed` à `["debout"]` pour le retour avec une charge fragile. Si le personnage doit conserver cette charge, prévoir un contournement ou un monte-charge réellement accessible. Rejouer depuis la récupération de la charge.
- Limiter `max_step_up` à 0,15 m pour la posture debout. Le retour par les marches descendantes reste praticable. La montée échoue. Vérifier l’accès depuis chaque point de reprise.

## Lever le profil

Découper le tracé aux portes, virages, changements de pente, paliers et endroits où la posture peut changer. Relever les points au sol en coordonnées `[x, y, z]` avec Y vertical vers le haut. Convertir les axes au besoin. Utiliser une même unité de longueur. Sur chaque section, mesurer le minimum de la largeur praticable et de la hauteur libre sous tout le parcours. Tenir compte du débattement des portes et du volume balayé au virage. Pour une porte mobile, contrôler séparément chaque état pertinent.

| Champ | Mesure |
| --- | --- |
| `name`, `unit` | Nom du passage et unité. |
| `side_margin`, `head_margin` | Réserve horizontale **par côté** et réserve au-dessus de la tête, nulles par défaut. Ne pas les déduire une seconde fois lors de la mesure. |
| `stations` | Liste de points ordonnés. Renseigner `name`, `at`, `width` et `headroom` à chaque point. `change` vaut `false` par défaut. Utiliser `true` seulement si la transition entre les postures admises peut réellement y être jouée. |
| `sections` | Liste ordonnée avec exactement une section par paire de stations consécutives. Donner `name`, `width` et `headroom`. Les noms de toutes les sections et stations sont distincts. |
| `postures` | Table nommée des gabarits avec dimensions et limites de mouvement. |
| `trips` | Table de trajets à tester individuellement. Inclure l’aller et le retour si la mission l’exige. |

Une section continue sans `steps` ou avec `steps` égal à zéro désigne un sol plat ou une rampe droite. Son angle vient de la dénivellation divisée par la longueur horizontale, puis de l’arc tangente. Fournir un nombre entier positif `steps` pour des marches régulières, jusqu’à 100 000 par section. La dénivellation divisée par ce nombre donne la hauteur signée de marche. La longueur horizontale divisée par le même nombre donne la profondeur de giron. Décrire un seuil isolé avec une seule marche et son espace d’appui. Séparer les volées irrégulières et les paliers. Un ascenseur ou une échelle sans progression horizontale nécessite un contrôle spécifique des transitions.

Chaque posture décrit sa largeur totale `width`, sa hauteur `height` et cinq limites positives ou nulles. Renseigner `max_step_up` et `max_step_down` pour la montée et la descente d’une marche isolée, `min_tread` pour le giron et `max_up_deg` et `max_down_deg` pour les angles admissibles des rampes en degrés, strictement inférieurs à 90. Mesurer ces limites avec la collision réelle, y compris les équipements.

Dans chaque trajet, fournir la liste `allowed` des postures compatibles, la posture initiale `start` et la posture finale `finish`. Ces deux postures doivent figurer dans la liste. Mettre `reverse` à `false` pour suivre les stations dans l’ordre et à `true` pour les parcourir à rebours. Les postures initiale et finale s’appliquent dans le sens choisi. Le calcul est borné à 200 000 combinaisons station et posture, cumulées sur les trajets.

## Lire les résultats

À chaque station, le calcul conserve les postures atteignables avec le nombre minimal de changements. Si plusieurs suites nécessitent autant de changements, il privilégie la plus grande marge libre minimale. Un changement exige que les deux gabarits tiennent sur place. Il peut aussi être réalisé sur la première ou la dernière station si celle-ci l’autorise.

`trips` donne pour chaque trajet `passable`, la longueur horizontale `run`, les `sections` dans l’ordre parcouru, les `changes` et la réserve `min_free` après déduction des marges. La réserve est la plus petite valeur entre l’espace latéral restant par côté et l’espace restant en hauteur. Les angles et hauteurs de marche sont vérifiés séparément. Si aucun passage complet n’est trouvé, `blocked_at` identifie la première transition impossible et `failures` indique les raisons pour chaque posture. Vérifier également les stations adjacentes citées dans ces raisons.

| Signal | Cause modélisée |
| --- | --- |
| `WIDTH`, `HEADROOM` | Réserve insuffisante par côté ou au-dessus du corps. |
| `SLOPE` | Angle de rampe excessif dans le sens testé. |
| `STEP_UP`, `STEP_DOWN`, `TREAD` | Marche trop haute à gravir ou descendre, ou giron trop court. |
| `POSTURE` | Le gabarit requis ne peut pas être adopté à cette station. |

Le code 0 correspond à un passage dans les bornes, le code 1 à des écarts et le code 2 à une entrée invalide. Ce relevé suppose un couloir continu et des sections homogènes. Il ne simule ni les trajectoires de rotation, ni la foule, ni la physique des mouvements, ni les animations de transition. Confirmer le balayage du gabarit dans le moteur, la caméra, le suivi des compagnons et le retour après rechargement.
