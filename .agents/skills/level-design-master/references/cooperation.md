# Synchroniser plusieurs partenaires sur des mécanismes

Faire un essai à deux, en inversant les places de départ et les rôles. Chronométrer séparément l’arrivée, le contact, l’activation complète et la libération. Un poste atteint à temps peut encore empêcher la synchronisation si son animation de préparation est trop longue.

```sh
python scripts/coop.py assets/coop.json --json
```

Dans [la cale sèche](../assets/coop.json), Iris et Noé ont les mêmes droits au premier sas. En envoyant Iris à tribord, le sas est libéré dès 6 s, mais personne ne peut ensuite assurer le rôle requis de son côté. Le premier sas s’ouvre plus tard dans la solution complète.

| Étape | Partenaire et poste | Arrivée | Appui | Activation | Libération |
|---|---|---:|---:|---:|---:|
| Sas | Iris à bâbord | 6 s | 6 s | 6 s | 7,5 s |
| Sas | Noé à tribord | 3 s | 5,8 s | 5,8 s | 7,5 s |
| Charge | Iris à la console | 9,5 s | 9,5 s | 10,3 s | 11,5 s |
| Charge | Noé au treuil | 9,5 s | 9,5 s | 9,9 s | 11,5 s |

Noé doit attendre avant son premier appui. Au treuil, il reste actif 1 600 ms, dont 1 200 ms en commun avec la console. L’autre partenaire a besoin de 800 ms pour régler cette dernière.

## Préparer le relevé

- Donner `name`, la liste `sites` et les équipiers dans `actors`. Chacun a un départ `start`, les compétences `roles` et une vitesse entière positive `speed_m_s` en mètres par seconde. `ready_ms` est l’instant absolu où cet équipier devient disponible.
- Renseigner les trajets dans `links`, avec `from`, `to` et `distance_m` en mètres entiers positifs. `both` permet les deux sens. `delay_ms` ajoute un temps de porte ou de transition. `role` exige une compétence pour ce trajet. `after` le déverrouille seulement après la libération de l’étape nommée. Mesurer le chemin circulable et conserver les délais de montée ou de franchissement. Le temps par liaison est arrondi à la milliseconde supérieure.
- Dans `stages`, ordonner les mécanismes. Donner un `id`, une fenêtre `window_ms` de deux instants absolus inclusifs, un écart maximal `sync_ms` entre le premier et le dernier appui et une durée commune `hold_ms`. Tous les appuis et la libération doivent tenir dans la fenêtre. Il est possible de rejoindre le poste avant son ouverture.
- Chaque élément de `posts` exige un équipier distinct avec le `role` demandé au `site` indiqué. `press_ms` restreint éventuellement l’instant absolu de contact entre deux bornes inclusives. `setup_ms` est la préparation après contact. `max_hold_ms` borne la durée de maintien à partir de l’activation complète jusqu’à la libération. Sans plafond particulier, le partenaire peut tenir jusqu’à la fin de la fenêtre.

## Lire la recherche et rejouer les limites

Pour chaque affectation, le calcul cherche les trajets les plus rapides puis le premier intervalle commun compatible avec arrivées, préparations, décalage d’appui et fatigue. Il conserve les positions finales distinctes pour le mécanisme suivant. À positions identiques, l’équipe arrivée en premier peut attendre pour reproduire une solution ultérieure. Les joueurs non affectés restent sur place jusqu’à la libération commune. Pour une progression où ils peuvent prendre de l’avance, établir un autre essai avec les positions réelles de départ.

Dans l’exemple, fixer la fermeture de `charge` à 11 499 ms empêche la fin. À 11 500 ms la solution revient. Avec les horaires d’origine, ramener `max_hold_ms` du treuil à 1 349 ms rend la synchronisation impossible. À 1 350 ms, Noé doit appuyer exactement 250 ms après Iris. Une réussite à la limite justifie un nouveau test avec les délais d’entrée, le réseau et la perception des signaux.

`COOP_BLOCK` donne la première étape impossible dans ce modèle. Examiner `progress` pour distinguer manque de joueurs, incompatibilité des rôles, chemin verrouillé, arrivée tardive, fatigue et désynchronisation. Les compteurs classent chaque affectation rejetée selon le premier motif rencontré. Tester un chemin de repli, une télécommande ou un maintien automatique après déconnexion si le projet les prévoit.

Les durées sont déterministes. Les trajets n’imposent ni capacité partagée ni collision entre équipiers. Valider le croisement, la visibilité des signaux et la reprise de partie séparément. Le modèle accepte jusqu’à six équipiers, 128 sites, 512 liaisons et 40 étapes. La limite `max_states` est de 100 000 affectations par défaut et de 200 000 au plus. En cas de `SEARCH_LIMIT`, la faisabilité reste indéterminée. Le code de sortie est 0 en cas de réussite, 1 pour un blocage ou une recherche incomplète et 2 pour une entrée invalide.
