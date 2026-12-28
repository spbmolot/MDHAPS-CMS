# Importations et bac à sable

## Préparer le fichier

Sauvegardez le site et lancez `init_db.py` pour la migration `028`. Ouvrez `/transfer` avec le droit `content:write`. Chaque envoi en UTF-8 est limité au total à 8 Mio, 1 000 entrées source, y compris les entrées ignorées, et 120 000 caractères par champ. Scindez les gros exports par date ou par page de l’API. L’ancienne API sans `migration: true` accepte 2 Mio et 200 entrées.

Exportez uniquement les contenus que vous pouvez partager. Retirez les secrets et les données personnelles avant l’envoi. L’assistant détecte le format d’après la structure et ignore les entrées privées, protégées par mot de passe ou réservées au système qu’il reconnaît. Évitez les formats mélangés, les DTD et les déclarations d’entités XML. Les nouveaux exemples figurent dans `examples/migration/`.

| Source | Données à enregistrer | Exemple |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | Dans « Outils → Exporter », choisissez les articles ou les pages au format XML. | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | Enregistrez la réponse JSON avec `type`, `link`, `title.rendered` et `content.rendered`. | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | Utilisez `data.posts` ou `db[0].data.posts`. Le HTML est prioritaire. Vérifiez si des cartes manquent après la simplification des contenus Lexical, Mobiledoc et texte. | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | Enregistrez `data` pour `node--article` ou `node--page` avec `attributes.body` et `path.alias`. Préférez le texte traité. | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | Utilisez `data` de `/api/index.php/v1/content/articles` avec `attributes.text` ou `introtext` et `fulltext`. Conservez uniquement les articles publics. | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | Utilisez `items` avec `content_html` ou `content_text`, `item` avec `content:encoded` pour RSS ou `entry` avec `content` pour Atom. Vérifiez les titres déduits et les résumés repris en l’absence du texte intégral. | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | Fournissez `title` et `body` ou `content` dans un fichier CSV avec en-tête, un tableau JSON ou un objet contenant `items`. Indiquez l’ancienne `url` si possible. | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## Export WordPress facultatif en ligne de commande

Dans `core/api`, remplacez l’adresse de l’exemple par l’adresse publique de base du site. Seuls les articles et pages publics sans mot de passe sont accessibles en HTTPS sur le port 443. Les connexions authentifiées, les proxys et les redirections sont exclus.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

Après une interruption, relancez la commande avec `--resume`. Utilisez un nouveau dossier si les filtres ou les données changent. Choisissez `--types posts pages`, une période UTC telle que `--after 2024-01-01 --before 2025-01-01` ou une limite telle que `--limit 500`. Consultez `--help`. Pour le contenu, sélectionnez un ou plusieurs fichiers `part-*.json` issus de la même exécution. L’assistant les regroupe dans l’ordre numérique. La sélection complète ne doit pas dépasser 8 Mio et 1 000 entrées.

Avec `--media`, l’outil peut enregistrer les images JPEG, PNG, WebP et GIF de `wp-content/uploads` du même site pour `img src` et `featured_media`. Chaque fichier est limité à 8 Mio et 25 Mpx. Réglez `--media-limit` entre 1 et 1 000 URL. Conservez `media-map.json` avec `media/`.

## Vérifier et importer

1. Vérifiez le HTML nettoyé, les avertissements et les champs obligatoires. Le titre et le corps doivent être renseignés. Les scripts, les balises non prises en charge et les liens dangereux sont supprimés.
2. Vérifiez la translittération du cyrillique et les adresses réservées. En cas de conflit, choisissez un nom libre. L’assistant n’écrase aucun contenu existant.
3. Les contenus déjà importés sont ignorés même après renommage. Pour les exports WordPress WXR et CLI, l’adresse du site et l’identifiant de l’entrée forment une clé stable si les deux sont disponibles. Sinon, la comparaison repose sur l’ancienne URL absolue ou, à défaut, sur une empreinte. Comparez manuellement les versions marquées `changed`.
4. Pour copier les images associées, sélectionnez séparément le dossier d’export complet et confirmez l’envoi avec `media:write:own`. Le serveur ne consulte aucune URL distante. Les fichiers envoyés restent dans la médiathèque partagée même si vous annulez l’import.
5. Importez les brouillons sélectionnés par lots de 50. Si la destination change, relancez l’aperçu. Avec Default, les liens par URL vers les contenus sélectionnés et déjà importés utilisent `/blog/slug` pour les articles et `/slug` pour les pages. Vérifiez les autres liens manuellement.
6. Téléchargez le rapport des URL en CSV ou JSON. Vérifiez puis publiez les brouillons séparément avant de configurer les redirections. Contrôlez les thèmes personnalisés et Studio à part. Studio exige `blocks` pour les pages et ne propose pas de blog.

Prévoyez un transfert distinct des fichiers, utilisateurs, thèmes, commentaires, traductions et paramètres. Il n’est pas automatique.

## Préparer des modifications ciblées

Dans `/sandbox`, limitez la sélection à 1–1 000 fiches. Créez une copie, modifiez des champs ou blocs, comparez les chemins modifiés et prévisualisez. Les services Studio liés peuvent encore refléter les données en ligne. Cette copie de contenus sélectionnés ne convient pas à une sauvegarde complète du serveur.

Approuvez les modifications, vérifiez les adresses cibles et appliquez uniquement la sélection avec `content:publish`. Les fiches publiées sont mises à jour sur le site et les brouillons restent des brouillons. Résolvez les conflits avec la version actuelle avant de réessayer. Supprimer le bac à sable n’annule pas les modifications appliquées. Pour revenir en arrière, utilisez l’[historique des versions](content.md).
