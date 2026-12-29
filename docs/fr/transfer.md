# Importations et bac à sable

**`2.0.0-beta.3` n’est pas encore publiée. Utilisez uniquement une copie de test isolée. Conservez le code précédent, sauvegardez les données et vérifiez le retour en arrière avant la mise à jour.**

[MDHAPS 2.0.0-beta.3](releases.md) vérifie que vous contrôlez le site source avant tout import par nom de domaine. Les images restent privées pendant la vérification du contenu. Installez la même version de l’API et du panneau d’administration.

Sauvegardez le site et exécutez les migrations jusqu’à `032` incluse avec `init_db.py`. Ouvrez `/transfer` avec le droit `content:write`. L’import par domaine exige aussi `settings:manage` et Redis. Le stockage temporaire des images importées depuis des fichiers nécessite également Redis.

## Qui peut transférer des contenus

Transférez votre propre site ou intervenez à la demande de son propriétaire. Convenez avec le client des sources, de la destination, des contenus, des images et de la durée de conservation. La vérification du domaine établit le contrôle technique. Vérifiez séparément les autorisations des auteurs et les licences. Respectez les demandes de connexion, les CAPTCHA, les restrictions d’accès et les interdictions de téléchargement automatisé.

Confirmez votre habilitation uniquement si vous pouvez faire la déclaration suivante.

> Je suis autorisé à transférer les contenus et les images sélectionnés et à traiter les données personnelles qu’ils contiennent. J’ai vérifié les conditions d’utilisation de la source et la portée de ma mission.

Le transfert s’effectue sur votre installation MDHAPS. Conservez les exports et les rapports en dehors de Git et des répertoires publics. Retirez les mots de passe, les clés, les données de paiement, les listes de clients et les données personnelles superflues. Vérifiez aussi les légendes et les métadonnées des photos. Réservez l’accès aux personnes chargées du transfert. Supprimez les copies devenues inutiles.

## Import par domaine

Saisissez `example.org` ou l’adresse complète de l’installation, par exemple `https://example.org/blog`. Confirmez votre habilitation et choisissez une méthode de vérification. Recopiez exactement les valeurs fournies par l’assistant. Dans le tableau, `<base>` désigne l’adresse de l’installation, `<host>` le nom d’hôte et `<token>` le code reçu. Vous disposez de 15 minutes et de cinq essais. Attendez l’actualisation du DNS ou du cache du site avant de réessayer.

| Méthode | Opération sur le site source |
| --- | --- |
| `dns` | Créez un enregistrement TXT pour `_mdhaps.<host>` avec la valeur `mdhaps-site-verification=<token>`. |
| `file` | Placez dans `<base>/.well-known/` un fichier texte dont le nom et le contenu sont fournis par l’assistant. |
| `meta` | Insérez `<meta name="mdhaps-site-verification" content="<token>">` dans le `<head>` de la page d’accueil de l’installation. |
| `wordpress` | Téléchargez `mdhaps-ownership.php` depuis l’assistant, placez-le dans `wp-content/plugins/` et activez l’extension. Saisissez le code dans Réglages → MDHAPS. Vérifiez `<base>/wp-json/mdhaps/v1/ownership`. |
| `api` | Renvoyez `{"proof":"<token>"}` à l’adresse `<base>/.well-known/mdhaps-verification.json`. |

Lancez la vérification. Tant qu’elle n’a pas abouti, l’assistant demande uniquement la preuve de contrôle. Demandez un nouveau code si le précédent expire. Gardez vos mots de passe, clés d’API et accès DNS confidentiels. Publiez uniquement un code que vous avez vous-même demandé pour cette installation.

Servez le fichier en `text/plain` et la réponse de l’API en `application/json`. Dans MDHAPS Ownership, collez uniquement le code et cliquez sur `Publish for 15 minutes`. Pour le révoquer, cliquez sur `Revoke` ou désactivez l’extension. Lancez l’analyse dans les 15 minutes suivant la réception du code. L’assistant le vérifie de nouveau avant le téléchargement. Le flux entier doit tenir dans 8 Mio et 1 000 entrées, même pour une sélection plus petite.

Vérifiez ensuite la source détectée. Choisissez une limite de 1 à 1 000 articles et pages publics WordPress ou un seul flux public RSS, Atom ou JSON Feed. Indiquez le chemin du flux dans l’installation à partir de la racine du domaine, par exemple `/blog/feed/`, sans paramètres ni fragment. Le téléchargement automatique des images est réservé à WordPress. Si la détection échoue, vérifiez le chemin ou chargez manuellement un export autorisé. Attendez la fin de l’analyse, puis retirez la preuve et désactivez l’extension temporaire.

Dans l’assistant WordPress, `wp_type` sélectionne les articles (`posts`), les pages (`pages`) ou les deux (`both` par défaut). Dans ce dernier cas, ils alternent dans la limite globale. Pour chaque type, comparez dans `wp_counts` (`total`, `included`, `skipped`, `remaining`) le total déclaré et les nombres d’éléments inclus, ignorés et restants. Pour la suite, choisissez un type ou exportez par période en ligne de commande. Omettez cette option pour les flux.

L’assistant utilise HTTPS public sur le port 443, vérifie les adresses, exclut les réseaux internes, les connexions authentifiées et les redirections et respecte `robots.txt`. L’analyse autorise une requête par seconde et par hôte, jusqu’à 240 requêtes en cinq minutes. Réduisez la sélection en cas de dépassement. Si le site interdit les téléchargements, demandez un export au propriétaire.

## Transférer un grand site WordPress par lots

Dans les imports, choisissez le transfert WordPress par lots. Vérifiez vos droits sur l’installation exacte, chemin compris. Choisissez les articles, les pages ou les deux. Les images nécessitent `media:write:own`. Lancez d’abord l’inventaire. L’assistant lit jusqu’à 100 000 éléments publics par lots de 1 à 50 sans créer de brouillons.

Vérifiez la liste et confirmez séparément la création des brouillons. Les images rejoignent alors la médiathèque. Les fichiers peuvent avoir une adresse publique avant la publication. Le système enregistre les modifications et la position de lecture de chaque lot ensemble. Vous pouvez fermer l’onglet.

Chaque validation autorise 240 requêtes, y compris les contrôles des droits et des règles du site. Validez à nouveau la même adresse après 15 minutes ou à épuisement du quota. Un nouveau code remplace la session précédente. Après une coupure ou un redémarrage, ouvrez la tâche et reprenez à partir du dernier lot enregistré. Si la liste source a changé, relancez la comparaison.

Après une pause, l’assistant reprend la dernière méthode de vérification du journal de la tâche et fournit un nouveau code. Le propriétaire du site source publie lui-même le code et peut le révoquer. Le lien vers les réglages de l’extension WordPress ne transmet pas le code. Cliquez sur le bouton de vérification. Une fois les droits confirmés, l’assistant reprend l’inventaire ou la comparaison. La création de brouillons exige toujours une confirmation distincte.

Avant le lancement, comparez la source, le dernier import et le brouillon actuel. Les corrections de la rédaction sont conservées. Examinez les conflits, les éléments disparus et les fichiers indisponibles. L’annulation conserve les fichiers et distingue les brouillons intacts de ceux qui ont été modifiés. La publication et le changement de domaine nécessitent deux validations distinctes.

Téléchargez le journal des contenus, liens et images `report.csv`, la table des adresses `redirects.csv` et le bilan des lots `summary.json`. Cherchez les boucles, les chaînes et les destinations manquantes. La table signale les risques d’erreur 404. Pour contrôler les réponses HTTP après publication, enregistrez la table sous le nom indiqué, remplacez l’adresse d’exemple par celle de votre site et exécutez la commande suivante depuis `core/api`.

```bash
python -m scripts.wp_redirects --origin https://www.example.org --input redirects.csv --output result.csv --offset 0 --limit 100
```

La commande vérifie jusqu’à 500 lignes par exécution à raison d’une requête par seconde au maximum, sans suivre les redirections. Modifiez `--offset` et choisissez un nouveau fichier de sortie pour la suite. Annuler la migration `030` supprime le journal et les points de reprise. Faites d’abord une sauvegarde.

## Copies temporaires

Redis conserve un espace privé par compte pendant 30 minutes à compter de la vérification du domaine ou de la création de l’espace pour les fichiers. Un nouvel espace remplace le précédent. L’annulation ou l’expiration supprime la copie temporaire. Les brouillons et médias déjà créés restent en place. Limitez l’accès à Redis sur votre serveur. Les données peuvent subsister dans les instantanés et les sauvegardes. Fixez leur durée de conservation.

L’espace privé accepte jusqu’à 100 images pour un total de 32 Mio, chacune limitée à 8 Mio et 25 Mpx. L’assistant prend en charge les images fixes JPEG, PNG, WebP et GIF et supprime leurs métadonnées.

Le journal d’audit conserve la méthode, l’hôte, l’identifiant de l’opération, les événements et les compteurs. Il exclut les codes de vérification et le texte des articles. Limitez l’accès à ce journal et à ceux du proxy.

## Préparer le fichier

Pour un fichier local, confirmez vos droits avant l’aperçu. L’API exige `rights: true` pour `/api/transfer/preview` et `/api/transfer/apply`, y compris pour les anciens clients. Envoyez `confirm: true` uniquement pour enregistrer la sélection vérifiée. Consultez les exemples de requêtes dans `examples/migration/README.md`.

Chaque envoi en UTF-8 est limité au total à 8 Mio, 1 000 entrées source, y compris les entrées ignorées, et 120 000 caractères par champ. Scindez les gros exports par date ou par page de l’API. L’ancienne API sans `migration: true` accepte 2 Mio et 200 entrées.

Les scripts d’installation du serveur limitent le corps de chaque requête à 12 Mio dans Nginx et IIS. Lors de l’envoi de fichiers locaux, l’échappement des guillemets et des sauts de ligne en JSON augmente la taille de la requête. Si le serveur la refuse en raison de sa taille, divisez l’export en parties plus petites même si le fichier respecte la limite de 8 Mio.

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
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

Chaque lancement, même avec `--resume`, exige `--confirm-rights` et `--verify`. Choisissez l’une des cinq méthodes ci-dessus. Placez le nouveau code à l’endroit indiqué et appuyez sur Entrée dans les 15 minutes. Retirez le code après l’export. Enregistrez les données dans un dossier privé hors de Git et de la racine du site. Pendant un export prolongé, l’outil revérifie le code et `robots.txt` toutes les cinq minutes. Pour un export de plus de 15 minutes, choisissez une méthode qui conserve le code plus longtemps, par exemple un fichier.

Après une interruption, relancez la commande avec `--resume`. Utilisez un nouveau dossier si les filtres ou les données changent. Choisissez `--types posts pages`, une période UTC telle que `--after 2024-01-01 --before 2025-01-01` ou une limite telle que `--limit 500`. Consultez `--help`. Pour le contenu, sélectionnez un ou plusieurs fichiers `part-*.json` issus de la même exécution. L’assistant les regroupe dans l’ordre numérique. La sélection complète ne doit pas dépasser 8 Mio et 1 000 entrées.

Avec `--media`, l’outil peut enregistrer les images JPEG, PNG, WebP et GIF de `wp-content/uploads` du même site pour `img src` et `featured_media`. Chaque fichier est limité à 8 Mio et 25 Mpx. Réglez `--media-limit` entre 1 et 1 000 URL. Conservez `media-map.json` avec `media/`.

## Vérifier et importer

1. Vérifiez le HTML nettoyé, les avertissements et les champs obligatoires. Le titre et le corps doivent être renseignés. Les scripts, les balises non prises en charge et les liens dangereux sont supprimés.
2. Vérifiez la translittération du cyrillique et les adresses réservées. En cas de conflit, choisissez un nom libre. L’assistant n’écrase aucun contenu existant.
3. Les contenus déjà importés sont ignorés même après renommage. Pour les exports WordPress WXR et CLI, l’adresse du site et l’identifiant de l’entrée forment une clé stable si les deux sont disponibles. Sinon, la comparaison repose sur l’ancienne URL absolue ou, à défaut, sur une empreinte. Comparez manuellement les versions marquées `changed`.
4. Les images nécessitent `media:write:own`. Pour un import de fichiers, sélectionnez séparément tout le dossier exporté. Vérifiez les images associées avant de confirmer la création des brouillons. Dès leur ajout à la médiathèque, les images sont accessibles au public par URL, même si le texte reste un brouillon.
5. Importez les brouillons sélectionnés par lots de 50. Si la destination change, relancez l’aperçu. Avec Default, les liens par URL vers les contenus sélectionnés et déjà importés utilisent `/blog/slug` pour les articles et `/slug` pour les pages. Vérifiez les autres liens manuellement.
6. Téléchargez le rapport des URL en CSV ou JSON. Vérifiez puis publiez les brouillons séparément avant de configurer les redirections. Contrôlez les thèmes personnalisés et Studio à part. Studio exige `blocks` pour les pages et ne propose pas de blog.

Prévoyez un transfert séparé des autres fichiers, comptes, thèmes, extensions, commentaires, liens entre traductions et paramètres.

## Retrait d’autorisation et réclamations des titulaires de droits

Si vous détenez les droits, contactez en privé le responsable du site de destination. Précisez les URL de l’original et de la copie, les contenus concernés, votre qualité, l’action souhaitée et un moyen sûr de vous répondre. Évitez de publier des documents personnels ou des mots de passe dans un espace public.

Le responsable du site devrait indiquer comment le joindre. À réception d’une demande, arrêtez le transfert, supprimez la copie temporaire, demandez à l’administrateur du site source de retirer le code et révoquez les accès si nécessaire. Restreignez l’accès aux pages, aux images et aux copies en cache concernées pendant l’examen. Vérifiez le mandat, les licences et les journaux pertinents. Consignez la décision, corrigez ou supprimez les copies concernées et répondez en privé. Le retrait du code seul n’annule pas l’import.

## Préparer des modifications ciblées

Dans `/sandbox`, limitez la sélection à 1–1 000 fiches. Créez une copie, modifiez des champs ou blocs, comparez les chemins modifiés et prévisualisez. Les services Studio liés peuvent encore refléter les données en ligne. Cette copie de contenus sélectionnés ne convient pas à une sauvegarde complète du serveur.

Approuvez les modifications, vérifiez les adresses cibles et appliquez uniquement la sélection avec `content:publish`. Les fiches publiées sont mises à jour sur le site et les brouillons restent des brouillons. Résolvez les conflits avec la version actuelle avant de réessayer. Supprimer le bac à sable n’annule pas les modifications appliquées. Pour revenir en arrière, utilisez l’[historique des versions](content.md).
