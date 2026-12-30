# Chiffrer la durée d’une campagne à embranchements

```sh
python scripts/campaign.py assets/campaign.json --json
```

Une seule variante est jouée par chapitre. Dans [les îlots](../assets/campaign.json), le chantier donne un laissez-passer pour les quais, tandis que la balise donne le code pour traverser la brume. Il existe deux parcours complets, de 35 min 55 s et 39 min 10 s. Ajouter les deux alternatives ou les 550 s d’annexes surestimerait la durée d’une partie principale.

## Déclarer ce que joue une personne

- Donner `name`, les limites `min_s` et `max_s` en secondes actives et les gains de départ `initial` s’ils existent. Un gain permanent est un nom unique, par exemple un accès ou une compétence acquise.
- Dans `chapters`, ordonner les chapitres par progression obligatoire et fournir un `id` par chapitre. Dans `routes`, une variante possède un `id` distinct dans toute la campagne, `active_s` en secondes entières positives ou `null` si la durée est inconnue. Les `needs` doivent tous être acquis avant la variante. Les `grants` persistent à partir du chapitre suivant.
- Dans `side`, enregistrer les contenus annexes avec leur identifiant et leur durée connue ou inconnue. Leur somme décrit un inventaire et reste exclue du temps principal. Si une annexe fournit la seule clé obligatoire, déplacer cette séquence dans la progression principale ou créer une autre source.
- Pour chaque variante, conserver à part la source de l’estimation, la version, les essais et les incertitudes. Faire des calculs séparés par difficulté et profil. Ne jamais transformer les heures souhaitées en temps de jeu supposé mesuré.

## Relire le chemin le plus court et les impasses

`CHAPTER_TRAP` indique une suite d’options légales ne laissant aucun choix au chapitre suivant. `UNUSED_ROUTE` signale une variante impossible à atteindre. `CAMPAIGN_BLOCKED` indique qu’aucune fin n’est accessible. Vérifier le premier gain absent et la possibilité de revenir sur la décision. Pour produire une impasse, exiger aussi `laissez-passer` dans la variante `Naviguer dans la brume`.

Les parcours entièrement chiffrés donnent les deux témoins extrêmes. `UNBUDGETED` garde chaque branche incomplète hors des durées annoncées. Le champ `gaps` indique la moyenne à viser sur les missions non chiffrées pour entrer dans la fourchette, selon les extrêmes de durée connue pour chaque nombre de missions manquantes. Une borne supérieure inférieure à une seconde signale un budget déjà épuisé. Les durées manquantes ne valent jamais zéro seconde dans une partie validée.

Le calcul fusionne les états dont les gains encore utiles et le nombre de durées manquantes sont identiques. Il conserve les durées extrêmes et compte les variantes sans les additionner. Limites de 200 chapitres, 32 variantes chacun et 200 000 transitions. Les dépenses, gains perdus, périodes cycliques et retours en arrière exigent un modèle de [choix](choix.md) ou des [traces](traces.md) du jeu.
