# Centre de traduction

## Configurer les langues

Dans `/settings/locales`, activez les langues et choisissez la langue par défaut. L’interface prend en charge l’anglais, le russe, l’arabe, l’allemand, l’espagnol, le français, l’hindi, le japonais, le portugais et le chinois. Les langues de l’interface et du contenu sont indépendantes. Une langue demandée peut n’avoir aucun contenu publié. Vérifiez la navigation, les formulaires et les métadonnées dans chaque langue publique.

## Passer de 12 à 16 semaines

1. Publiez un service avec un délai de 12 semaines et préparez deux traductions. Enregistrez à nouveau l’original avec 16 semaines. Ouvrez `/translations`, filtrez par type ou par titre et sélectionnez les traductions obsolètes.
2. Ouvrez une cellule. Comparez l’ancien original, le nouveau et la valeur traduite. Corrigez le texte et toute valeur répétée dans les blocs. Confirmez la traduction par rapport à la source actuelle et soumettez-la ou publiez-la selon vos droits.
3. Revenez au même filtre. La seconde langue doit encore demander une intervention. Répétez l’opération pour cette langue et vérifiez la page publique et le [rapport SEO](seo.md).

## Lire la matrice

| État        | Action                                                                     |
| ----------- | -------------------------------------------------------------------------- |
| `missing`   | Créer une traduction dans la langue cible.                                 |
| `unknown`   | Historique source incomplet. Comparer manuellement l’intégralité du texte. |
| `stale`     | Examiner les différences enregistrées et actualiser cette traduction.      |
| `draft`     | Terminer les modifications avant de demander une révision.                 |
| `review`    | Demander une décision à la personne chargée de la révision.                |
| `published` | Confirmer l’URL publique et la source actuelle.                            |

La matrice compte les cellules par langue. Chaque page de résultats présente des originaux distincts. En cas de modifications simultanées, rouvrez la dernière traduction et résolvez les différences avant d’enregistrer. Le serveur utilise l’identifiant de révision et la version pour distinguer le remplacement d’une traduction de sa modification. La première requête après redémarrage construit un index des états en mémoire.

Pour comparer les champs traduisibles, PostgreSQL nécessite la migration `027`. Appliquez toutes les migrations en attente jusqu’à `028` incluse. La matrice ignore les styles de bloc `_design` et les champs de premier niveau marqués `shared: true`. L’historique conserve toutes les modifications. Si le texte traduit contient encore un ancien nombre, corrigez-le ou confirmez l’écart. Dans l’API, envoyez `confirm_numbers` avec la valeur actuelle de `expected_source_version`.
