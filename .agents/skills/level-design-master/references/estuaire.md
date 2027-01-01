# Passer d’une durée cible à une mission vérifiable

Le cas **Estuaire** sépare la conception d’une opération, les parcours praticables et les scènes à tester. Le personnage organise un sauvetage dans une station portuaire touchée par une crue. Les études servent de maquettes de conception. Elles ne s’additionnent pas pour justifier une durée de jeu.

## Essayer

Avec Python 3.9 ou plus récent, lancer depuis la racine du skill, vers un dossier neuf. Ouvrir `index.html` dans un navigateur. Aucun service externe n’est requis.

```sh
python scripts/studio.py assets/studio.json essai-estuaire
```

Pour une production, adapter le [manifeste](../assets/studio.json) et les entrées dans un dossier de données du jeu. Renseigner `mode` avec `project`. Passer `--project chemin-du-jeu` pour chercher les outils disponibles dans cette racine. Sans cette option, la recherche se limite au dossier du manifeste. Les références JSON sont relatives au manifeste concerné, y compris les deux références du directeur. Un champ facultatif `transmission` pointe vers les étapes d’une quête. `samples` associe les identifiants des séquences à des aperçus parmi `play`, `life`, `space` et `crisis`. Ces liens ouvrent les études correspondantes sans en fusionner les états ni supposer que leurs coordonnées coïncident.

## Dix opérations à adapter

| Besoin | Action et preuve attendue |
| --- | --- |
| 1. Durée | [Composer](expedition.md) un parcours principal avec une borne rapide. Chaque secteur apporte une décision ou un changement distinct. Contrôler les raccords dans le moteur. |
| 2. Verticalité | [Construire les étages](etages.md) et rejouer chaque profil avec la liaison verticale en panne. Le chariot peut être immobilisé si sa mission autorise ce cas et que le personnage peut encore sortir. |
| 3. Occupation | [Simuler les horaires](vie.md) puis la circulation jusqu’à l’abri. Rejouer le croisement entre PNJ et le dernier départ. |
| 4. Décor | Déduire le mobilier du service rendu, de la surface libre et de l’historique. Respecter les accès aux postes, les supports, les quantités essentielles et les voies d’évacuation. |
| 5. Échelle | Comparer chaque gabarit à une dimension documentée dans l’unité du moteur. Signaler les références manquantes. Contrôler les collisions dans le jeu après import des deux OBJ. |
| 6. Transformations | [Recharger la crise](crise.md) après chaque rupture. Le pont, les circuits, les personnes déjà secourues et les récompenses doivent conserver les bons états. |
| 7. Détours | Vérifier le gain du badge du gardien et la baisse de pression apportée par la plongeuse. Refaire le calcul sans détour lorsqu’une voie libre est plus rapide. |
| 8. Événement jouable | Tester les deux évacuations, les temps de réaction et les choix trop tardifs. Le temps de lecture reste indépendant du temps simulé. |
| 9. Parcours autonomes | [Rejouer les profils](directeur.md) avec et sans plans de salle. Conserver les échecs, les positions et les temps. |
| 10. Correction | Vérifier le coût des interventions, les chemins qui restent ouverts et les essais de contrôle. Rejouer les mêmes situations dans la version livrée. |

## Récupérer le travail

- `plan.json` est la maquette corrigée réutilisable en entrée. `secteur/layout.json` contient son résultat calculé. Dans `secteur/`, `play.html` permet de jouer ou de suivre une solution, `map.svg` montre la carte et `geometry.json` documente les volumes de `scene.obj`.
- `etages.obj` est un bâtiment différent. `storeys.json` contient ses gabarits et trajets. Les deux OBJ emploient le mètre et l’axe Y vertical. Les ouvrir séparément. Vérifier l’orientation et une dimension connue après import.
- `personnel.html` et `crise.html` sont indépendants. Les commandes de reprise concernent la crise. Exporter sa partie pour la transférer entre navigateurs. Les fichiers JSON nommés d’après les contrôles sont des résultats. Les paramètres sources restent dans le dossier du manifeste.
- `partners.json` et `passages.json` préparent les [échanges](partenaires.md). Le premier inventorie les demandes. Le second permet un contrôle externe du parcours. Un pointeur trouvé ne prouve pas qu’un outil a été exécuté.

L’atelier complet suppose que tous ces systèmes sont utiles. Pour un autre genre, employer la [revue ciblée](revue.md). Un circuit combine durée du tour, accélération, visibilité et portes. Une colonie combine emprises, logistique, approvisionnement, occupation et crise. Une partie de cartes mesure les décisions utiles, les coûts et les possibilités de réponse. Un monde ouvert sépare parcours à pied, conduite, fast travel et découverte. Les seuils de l’exemple n’ont aucune valeur universelle.
