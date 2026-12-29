# Centre de traduction

## Configurer les langues

Dans `/settings/locales`, activez les langues et choisissez la langue par défaut. L’interface prend en charge l’anglais, le russe, l’arabe, l’allemand, l’espagnol, le français, l’hindi, le japonais, le portugais et le chinois. Les langues de l’interface et du contenu sont indépendantes. Une langue demandée peut n’avoir aucun contenu publié. Vérifiez la navigation, les formulaires et les métadonnées dans chaque langue publique.

## Passer de 12 à 16 semaines

1. Publiez un service avec un délai de 12 semaines et préparez deux traductions. Enregistrez à nouveau l’original avec 16 semaines. Ouvrez `/translations`, filtrez par type ou par titre et sélectionnez les traductions obsolètes.
2. Ouvrez une cellule. Comparez l’ancien original, le nouveau et la valeur traduite. Corrigez le texte et toute valeur répétée dans les blocs. Confirmez la traduction par rapport à la source actuelle et soumettez-la ou publiez-la selon vos droits.
3. Revenez au même filtre. La seconde langue doit encore demander une intervention. Répétez l’opération pour cette langue et vérifiez la page publique et le [rapport SEO](seo.md).

Quand `minimum_weeks` passe de 12 à 16, Studio actualise automatiquement le libellé. Relisez les descriptions où figure encore l’ancien délai. L’exemple précédent suppose que les deux traductions le mentionnent. Modifier un champ partagé ne suffit pas à justifier une révision de toutes les langues.

À l’ouverture d’une nouvelle traduction, l’éditeur charge en parallèle le schéma et le contenu. Si une requête échoue, relancez le chargement. L’éditeur attend les deux réponses pour éviter d’afficher un champ vide.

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

Pour comparer les traductions dans PostgreSQL, appliquez toutes les migrations en attente jusqu’à la migration `032` incluse. La matrice ignore les styles de bloc `_design` et les champs de premier niveau marqués `shared: true`. L’historique conserve toutes les modifications. Si le texte traduit contient encore un ancien nombre, corrigez-le ou confirmez l’écart. Dans l’API, envoyez `confirm_numbers` avec la valeur actuelle de `expected_source_version`.

Le pourcentage mesure le remplissage des champs de texte traduisibles, y compris les champs imbriqués. Les champs partagés et les médias sont exclus. Les chaînes vides et les copies à l’identique dans un brouillon ne comptent pas. La publication permet de valider un texte identique. Vous pouvez omettre un champ, mais toute valeur transmise doit respecter son type. En cas d’écart, vérifiez les anciennes données.

Dans `core/api`, exécutez `python -m scripts.translation_quality` pour un contrôle en lecture seule. Après sauvegarde, lancez `python -m scripts.translation_quality --apply` pour recalculer les pourcentages enregistrés sans modifier le texte.

Le contrôle recherche des chiffres à côté du mot désignant les semaines. Vérifiez manuellement les délais écrits en toutes lettres. Si l’ancien nombre concerne un autre service, confirmez l’écart après vérification.

## Vérifier les pages existantes

Exécutez la première commande depuis `core/api`. Elle ne modifie rien. Vérifiez le rapport et la sauvegarde. Suspendez les modifications pendant la deuxième commande. Elle ajoute des identifiants aux fiches actuelles et aux correspondances certaines dans les traductions. Les textes et l’historique sont conservés.

```sh
python -m scripts.block_identity
python -m scripts.block_identity --apply
```

Examinez `unresolved` dans l’éditeur. Corrigez les entrées signalées par `invalid`. Si `conflicts` indique des conflits, relancez la vérification. Les 50 premiers cas figurent dans `examples`. Les identifiants attribués sont conservés lors des exécutions suivantes.

Si deux citations ne peuvent pas être associées automatiquement, comparez-les à l’original dans l’éditeur de traduction et choisissez la source de chacune. Si les identifiants manquent dans l’original, enregistrez-le avec les droits de modification ou demandez à un administrateur de préparer les anciennes pages. Avant de publier, testez l’affichage mobile et l’annulation.

## Vérification des nombres

Si le délai passe de 12 à 16 semaines, vérifiez chaque champ signalé dans chaque langue concernée. Le contrôle reconnaît aussi ١٢, １２ et १२. Corrigez la traduction ou confirmez chaque écart volontaire séparément. Recommencez après toute modification.

Pour `submit`, la réponse `422` portant le code `review_numbers` énumère tous les champs concernés dans `detail.checks`. Renvoyez la même révision avec les valeurs vérifiées de `numbers[].id` dans `number_confirmations`. L’option générale `confirm_numbers` s’applique uniquement à la mise à jour directe d’une traduction. En cas de `number_review_expired`, annulez toute publication programmée, rouvrez la révision et soumettez-la à nouveau.
