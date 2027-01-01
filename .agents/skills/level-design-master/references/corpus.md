# Atlas du level design

Utiliser cette collection pour répondre à une question de conception précise. Le [corpus structuré](../assets/corpus.json) rassemble 165 jeux, 21 familles qui se recoupent, 30 comparaisons guidées et 393 liens annotés dont 84 avis individuels. Une fiche examine une situation d’un jeu. L’année correspond à la sortie complète du jeu ou de l’édition nommée, sauf mention explicite de l’accès anticipé. Les modes et tests peuvent être plus récents. Pour départager des solutions, poursuivre dans l’[atelier comparatif](atelier-atlas.md).

## Trouver deux exemples en peu de temps

Depuis le dossier du guide, avec [corpus.py](../scripts/corpus.py) et Python 3.9 ou plus récent, sans paquet supplémentaire ni accès réseau. En accès distant, prendre ce script et les données de la même révision. Pour l’export HTML, conserver ensemble le [gabarit](../scripts/corpus_view.html), les [contrôles](../scripts/atlas_controls.js), le [moteur des essais](../scripts/atlas_lab.js), les [plans](../assets/atlas-plans.json), le [moteur de parcours](../scripts/atlas_routes.js) et l’[éditeur](../scripts/atlas_editor.js). Le fichier final intègre ces éléments. Le [studio de parcours](studio-parcours.md) permet de tester les références sur des situations originales.

```sh
python scripts/corpus.py --liste
python scripts/corpus.py --probleme respiration --limite 2
python scripts/corpus.py --probleme decor --source joueur --json
python scripts/corpus.py --genre fps --probleme menaces
python scripts/corpus.py --famille course --cherche virage
python scripts/corpus.py --jeu "Hades" --jeu "MARVEL SNAP"
python scripts/corpus.py --croiser tirs cartes --probleme choix --json
python scripts/corpus.py --html atlas.html
```

Le mode texte affiche quatre fiches par défaut et conserve l’ordre des titres explicitement demandés. Le mode JSON renvoie toutes les correspondances sauf limite explicite. Les filtres se cumulent. Une sélection par source retient les fiches contenant ce type de source et conserve les autres points de vue. Les accents et la casse n’ont pas d’importance. Une recherche de texte demande la présence de chaque terme. Le code de sortie vaut 0 en cas de succès, 1 si la recherche est vide et 2 en cas de filtre invalide, de titre ambigu ou de fichier inaccessible.

Le fichier HTML est autonome et doit avoir un nom neuf. Comparer des fiches même après avoir changé de filtre. Préparer une consigne puis la relire avant emploi. Les seules connexions nécessaires à la lecture des articles sont les liens ouverts volontairement. Les projets locaux et les noms de dépôts privés ne font pas partie des données du guide.

## Choisir une question

`--cherche` inclut les synonymes des familles, par exemple `city builder`. `--genre` cible uniquement les étiquettes exactes des fiches. Pour un hybride, `--croiser` sélectionne une référence de chaque famille dans l’ordre demandé. Le diagnostic optionnel donne une priorité et le résultat signale les cas hors diagnostic dans `cross.outside_topic`. Les identifiants dans `cross.shared` appartiennent aux deux familles. Le critère de départage est l’ordre éditorial. Le texte `duo` reste celui du diagnostic complet.

Sans exécuter de script, ouvrir `topics` dans le JSON, lire le champ `duo` et retrouver les deux premiers identifiants de `games` dans les fiches. Le duo reste celui du diagnostic complet même si un filtre supplémentaire restreint la liste. Une intersection vide invite à examiner séparément la famille et le problème. Les outils proposés ont chacun leur format de données. Lire le guide de l’outil et lui fournir les relevés du projet.

| Observation de départ | Option `--probleme` | Contrôles possibles |
| --- | --- | --- |
| Le niveau se termine trop vite | `duree` | [`shortcuts`](../scripts/shortcuts.py) · [`engagement`](../scripts/engagement.py) |
| Tout arrive en même temps | `respiration` | [`pressure`](../scripts/pressure.py) · [`pacing`](../scripts/pacing.py) |
| Les accessoires semblent posés au hasard | `decor` | [`dressing`](../scripts/dressing.py) · [`clearance`](../scripts/clearance.py) |
| Les ennemis s’empilent ou surprennent injustement | `menaces` | [`spawns`](../scripts/spawns.py) · [`pressure`](../scripts/pressure.py) |
| On se perd ou on suit seulement le marqueur | `cap` | [`framing`](../scripts/framing.py) · [`sightlines`](../scripts/sightlines.py) |
| La scène est belle en capture, confuse en mouvement | `beaute` | [`framing`](../scripts/framing.py) · [`staging`](../scripts/staging.py) |
| Les branches ou les cartes reviennent au même | `choix` | [`choices`](../scripts/choices.py) · [`cardturns`](../scripts/cardturns.py) |
| La courbe ou le saut se lit trop tard | `vitesse` | [`racing`](../scripts/racing.py) · [`jumps`](../scripts/jumps.py) |
| Un rôle attend pendant que l’autre joue | `equipe` | [`coop`](../scripts/coop.py) |
| La ville ou le moteur économique tourne tout seul | `economie` | [`economy`](../scripts/economy.py) · [`logistics`](../scripts/logistics.py) |
| Les parties procédurales se ressemblent | `variation` | [`seeds`](../scripts/seeds.py) · [`gates`](../scripts/gates.py) |
| La fenêtre de réponse est inconfortable | `geste` | [`reach`](../scripts/reach.py) · [`rhythm`](../scripts/rhythm.py) |
| On devine la solution au hasard | `preuve` | [`gates`](../scripts/gates.py) · [`choices`](../scripts/choices.py) |
| La faune et les habitants ne semblent pas vivre ici | `vivant` | [`population`](../scripts/population.py) · [`routines`](../scripts/routines.py) |
| La reprise ou le retour est fastidieux | `retour` | [`checkpoints`](../scripts/checkpoints.py) · [`shortcuts`](../scripts/shortcuts.py) |
| La règle suivante arrive avant la maîtrise | `apprendre` | [`gates`](../scripts/gates.py) · [`playtests`](../scripts/playtests.py) |
| L’arène avantage toujours le même camp | `equite` | [`openings`](../scripts/openings.py) · [`cover`](../scripts/cover.py) |
| Le passage entre deux modes casse la continuité | `transition` | [`streaming`](../scripts/streaming.py) · [`checkpoints`](../scripts/checkpoints.py) |
| Les étages se confondent ou restent inutiles | `verticalite` | [`storeys`](../scripts/storeys.py) · [`jumps`](../scripts/jumps.py) |
| Le détour ne vaut pas le trajet | `detour` | [`detours`](../scripts/detours.py) · [`expedition`](../scripts/expedition.py) |
| Le boss empile des attaques sans faire apprendre | `boss` | [`waves`](../scripts/waves.py) · [`pressure`](../scripts/pressure.py) |
| Les interactions ratent leur cible | `prise` | [`reach`](../scripts/reach.py) · [`clearance`](../scripts/clearance.py) |
| Le décor transformé ne change rien au jeu | `surface` | [`scene`](../scripts/scene.py) · [`gates`](../scripts/gates.py) |
| On a tout collecté sans comprendre le monde | `indices` | [`objectives`](../scripts/objectives.py) · [`choices`](../scripts/choices.py) |
| La mission mobile devient une simple escorte | `convoi` | [`coop`](../scripts/coop.py) · [`logistics`](../scripts/logistics.py) |
| Le joueur découvre trop tard où aller | `anticiper` | [`sightlines`](../scripts/sightlines.py) · [`framing`](../scripts/framing.py) |
| Le second passage ressemble au premier | `revisite` | [`shortcuts`](../scripts/shortcuts.py) · [`checkpoints`](../scripts/checkpoints.py) |
| La fin de mission tombe à plat | `exfiltration` | [`extraction`](../scripts/extraction.py) · [`coop`](../scripts/coop.py) |
| Les usages d’un même lieu se gênent | `interference` | [`traffic`](../scripts/traffic.py) · [`routines`](../scripts/routines.py) |
| Le suspense retombe dès que le danger disparaît | `suspense` | [`staging`](../scripts/staging.py) · [`pressure`](../scripts/pressure.py) |

Pour trouver un style, utiliser `--famille`. Les jeux de construction sont dans `batir`, les mondes ouverts dans `traversees`, les jeux de rythme dans `rythme`, les TCG dans `cartes`, les jeux de combat dans `combats`, la géolocalisation et la VR dans `immersif`. Les autres familles figurent dans `--liste`. Pour un hybride, examiner chaque activité et la transition entre elles. Une partie de cartes peut bénéficier de la lisibilité d’une bifurcation de roguelite sans reprendre ses déplacements.

## Ce qui plaît et ce qui échoue

- **La carte comme conversation.** Dans la [cuisine mobile d’Overcooked](https://arstechnica.com/gaming/2016/08/overcooked-review-co-op-cooking-game/), les plans de travail changent de place. [Un participant](https://steamcommunity.com/id/JaffaCaffa/recommended/448510/) retient particulièrement les rires du premier essai improvisé. Tester un changement de trajet sur un poste de service. Observer les échanges spontanés, puis vérifier que le nouveau venu conserve une tâche utile après le changement.
- **L’espace comme preuve.** [Un avis sur Return of the Obra Dinn](https://steamcommunity.com/profiles/76561198321757422/recommended/653530) valorise la possibilité de réfléchir seul. [Un avis sur The Exit 8](https://steamcommunity.com/id/spicygamethunder/recommended/2653790/) relève la frustration liée aux détails très discrets. Laisser le temps de réfléchir tout en vérifiant que les indices sont réellement perceptibles. Rejouer sans aide, avec un éclairage différent, puis avec un indice secondaire.
- **Le rythme comme choix.** Le [Directeur de Left 4 Dead](https://cdn.cloudflare.steamstatic.com/apps/valve/2009/ai_systems_of_l4d_mike_booth.pdf#page=81) peut relâcher la pression après un pic. Dans une mission coopérative, comparer une pause fixe et une reprise liée au regroupement. Mesurer le temps pendant lequel l’équipe peut effectivement se soigner ou décider où aller.

Ces rapprochements sont des interprétations. Ils ne mesurent ni la popularité d’un jeu ni la fréquence d’une opinion.

## Deux exemples de transposition chiffrée

Les chiffres ci-dessous décrivent des situations fictives de travail. Les remplacer par les valeurs du projet.

**Niveau court.** Avec 540 m effectivement parcourus à 4,5 m/s, la marche occupe 120 s. Trois interactions successives de 35 s donnent 225 s d’activité sans chevauchement. Une cible de six minutes laisse 135 s à concevoir. Prototyper une lecture du terrain, une intervention et une extraction qui réemploie le changement provoqué. Chronométrer ensuite le trajet le plus court, y compris si le joueur contourne une étape. Ne compter ni les chemins mutuellement exclusifs ni le temps de rechargement. Poursuivre avec le [calibrage sur des relevés comparables](references-jeu.md).

**Atelier encombré.** Trois postes consomment chacun deux pièces par minute. Avec une livraison toutes les deux minutes et quatre pièces par caisse, trois caisses suffisent pour un cycle sans marge. Prévoir séparément les contenants vides, le stock de sécurité justifié par les retards, les emplacements des travailleurs et la trajectoire du chariot. Vérifier les collisions en charge. Pour les ennemis, calculer plutôt les angles d’attaque simultanés et les fenêtres de riposte. Un nombre de caisses ou une surface de salle ne donne pas un nombre d’assaillants.

## Faire un essai exploitable

1. Relever dans le projet la caméra, l’activité principale, le public, la vitesse, le moyen de commande et le symptôme. Conserver une version témoin jouable.
2. Choisir deux fiches, nommer leurs scènes et lire les notes des sources. Rechercher un contre-exemple et une contrainte qui empêche une transposition directe.
3. Écrire une hypothèse réfutable. Exemple pour un retour au camp, ouvrir une liaison après l’objectif devrait réduire la répétition sans faire disparaître le choix initial du trajet.
4. Modifier une variable dans la scène réellement lancée. Garder conditions initiales, ennemis, graine et équipement identiques. Pour la découverte, utiliser des personnes différentes ou alterner l’ordre pour isoler l’effet de mémoire.
5. [Mesurer la partie](playtest.md). Distinguer durée active, attentes, hésitations, reprises et détours. Pour le tour par tour, comparer choix légaux, ordre des révélations et tours sans action utile. Relever les erreurs observées et demander ce qui les a motivées.
6. Rendre le résultat avec la scène, le témoin, la variante, les mesures, les échecs et la décision retenue. S’il manque une partie humaine ou une exécution réelle, l’indiquer. Conserver une conception originale, y compris pour les plans, les personnages et les ressources visuelles.

## Tenir le corpus à jour

La sélection privilégie une situation identifiable et documentée, une décision transférable, une limite connue et la complémentarité entre genres. Elle inclut aussi des contre-exemples. Une critique est un regard éditorial, une déclaration du studio explique une intention, un guide décrit une pratique et un avis individuel décrit une expérience. Deux liens peuvent refléter le même point de vue. Relire les pages avant de citer une affirmation précise et vérifier l’édition concernée.

Pour chaque ajout, renseigner un identifiant stable, l’année, les genres, la situation et les champs `design`, `appeal`, `art`, `transfer`, `test` et `trap`. Documenter une observation avec au moins deux liens distincts, dont un retour de joueur ou une critique de presse. Annoter chaque URL avec le rôle de la source, la version étudiée si nécessaire et le point précis soutenu. Ajouter la fiche à une famille et à un diagnostic au minimum. Si les deux premiers cas d’un diagnostic changent, réécrire `duo`. Conserver les noms et données de projets privés hors du corpus. Depuis la racine du dépôt, lancer `python -m unittest discover -s tests`. La pertinence et la disponibilité des liens demandent une vérification éditoriale.
