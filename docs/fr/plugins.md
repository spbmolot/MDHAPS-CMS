# Développer et déployer des extensions

## Deux exemples pour commencer

Le processus distinct `core/plugin-host` charge les modules JavaScript et Python et traite les requêtes de l’API. Les modules chargés s’exécutent avec les droits du compte de service. Examinez les sources et dépendances avant de démarrer le service. Utilisez un site de test avec le type de contenu standard `post`.

1. À la racine du dépôt, installez les dépendances et activez l’environnement Python. Dans un terminal privé, générez un `PLUGIN_HOST_SECRET` aléatoire pour les essais, par exemple avec la commande suivante. Transmettez la valeur aux deux processus via leurs environnements. Gardez le secret hors du dépôt et des journaux.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. Définissez `PLUGIN_HOST_URL=http://127.0.0.1:8030` dans l’environnement de l’API. Redémarrez l’API après avoir configuré les deux valeurs. Pour un site sans extensions, laissez les deux variables indéfinies. Voir [Configuration](configuration.md).
3. Utilisez un nouveau dossier pour les deux exemples vérifiés. Exécutez les commandes PowerShell suivantes depuis la racine avec `PLUGIN_HOST_SECRET` déjà défini dans ce terminal. Choisissez un dossier inutilisé aux exécutions suivantes.

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. Depuis un autre terminal, vérifiez `GET http://127.0.0.1:8030/health`. En tant qu’administrateur, ouvrez Extensions, choisissez Synchroniser avec le serveur puis activez `seo` et `reading-time`. Rechargez l’administration pour actualiser les fonctionnalités. Répétez le redémarrage du service et la synchronisation à chaque modification des fichiers d’extension.

## Vérifier le résultat

- Enregistrez un brouillon avec un titre et un paragraphe dans `body`. Laissez `meta_title` et `meta_description` vides. L’extension SEO remplit les champs vides et conserve le texte saisi manuellement. Après configuration de `siteUrl`, appelez `GET /api/ext/seo/sitemap.xml` via l’API du CMS. Vérifiez l’absence d’adresses de brouillons.
- L’exemple Python écrit `meta.reading_minutes`. Attribuez à `maxWords` une petite valeur positive et tentez d’enregistrer un article plus long. Une erreur de validation doit survenir et la version précédente rester intacte. Remettez la limite à zéro.
- Le point de terminaison d’estimation exige une session de rédacteur. Dans Bash, définissez `MDHAPS_TOKEN` sur le jeton d’accès utilisateur obtenu selon le [guide API](api.md). À la vitesse par défaut, le résultat indique trois mots et une minute.

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## Catalogue des exemples

Le répertoire `examples/plugins` contient les exemples vérifiés du tableau ci-dessous. Chaque dossier comporte un `README.md` avec les étapes d’installation, les réglages et les limites. Copiez les dossiers nécessaires dans `PLUGINS_DIR`, puis redémarrez le service, synchronisez et activez les plugins comme décrit plus haut. Les boutons des éditeurs et de la médiathèque apparaissent après le rechargement de l’interface d’administration et exigent les droits d’éditeur. Les exemples Python s’exécutent avec l’interpréteur de `PLUGIN_PYTHON`.

| Plugin              | Environnement | Emplacement                                               | Fonction                                                                                                                                                                                      |
| ------------------- | ------------- | --------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ai-assistant`      | JavaScript    | Éditeur de contenu, Éditeur de traduction, Médiathèque    | Propose des traductions, des reformulations, des textes SEO et Open Graph et des descriptions d’images via Ollama ou une API compatible OpenAI. Une personne relit et enregistre le résultat. |
| `atom`              | JavaScript    | `GET /api/ext/atom/feed.xml`                              | Sert un flux Atom 1.0 avec les 20 derniers articles publiés.                                                                                                                                  |
| `brand-dictionary`  | JavaScript    | Éditeur de contenu                                        | Vérifie le texte par rapport aux termes de marque recommandés sans modifier le brouillon.                                                                                                     |
| `image-palette`     | JavaScript    | Médiathèque                                               | Trouve les deux couleurs les plus fréquentes d’une image et les copie sous forme de codes HEX.                                                                                                |
| `indexnow`          | JavaScript    | Après la publication, la modification et la dépublication | Signale aux moteurs de recherche via IndexNow l’adresse d’un article modifié.                                                                                                                 |
| `json-feed`         | JavaScript    | `GET /api/ext/json-feed/feed.json`                        | Sert un flux JSON Feed 1.1 avec les 20 derniers articles publiés.                                                                                                                             |
| `json-ld`           | JavaScript    | `GET /api/ext/json-ld/post/:slug`                         | Sert le balisage schema.org Article au format JSON-LD d’un article publié : titre, dates, auteur et image.                                                                                    |
| `markdown-export`   | Python        | Éditeur de contenu                                        | Télécharge l’article en cours au format Markdown sans enregistrer de modifications.                                                                                                           |
| `photo-redaction`   | JavaScript    | Médiathèque                                               | Masque les zones choisies par des rectangles noirs opaques sur une nouvelle copie PNG.                                                                                                        |
| `photo-studio`      | JavaScript    | Médiathèque                                               | Crée une couverture 16:9, une vignette carrée et une copie WebP dans la médiathèque.                                                                                                          |
| `reading-time`      | Python        | À l’enregistrement, `POST /api/ext/reading-time/estimate` | Écrit `meta.reading_minutes` pour les articles et peut imposer une limite de mots.                                                                                                            |
| `rss`               | JavaScript    | `GET /api/ext/rss/feed.xml`                               | Sert un flux RSS 2.0 avec les 20 derniers articles publiés.                                                                                                                                   |
| `seo`               | JavaScript    | À l’enregistrement, `GET /api/ext/seo/sitemap.xml`        | Remplit les champs vides `meta_title` et `meta_description` des articles et sert le plan du site.                                                                                             |
| `text-stats`        | JavaScript    | Éditeur de contenu                                        | Compte les mots ou les caractères de chaque champ de texte sans modifier le brouillon.                                                                                                        |
| `translation-check` | Python        | Éditeur de traduction                                     | Repère les nombres et les variables absents de chaque champ traduit.                                                                                                                          |
| `typographer`       | Python        | Éditeur de contenu                                        | Affiche un aperçu des guillemets et des tirets russes sans modifier la source.                                                                                                                |
| `utm-builder`       | JavaScript    | Éditeur de contenu                                        | Construit des liens de campagne avec des balises UTM sans modifier le brouillon.                                                                                                              |
| `watermark`         | JavaScript    | Médiathèque                                               | Enregistre une copie WebP signée dans la médiathèque et laisse l’original intact.                                                                                                             |

## Écrire une extension

Pour démarrer en JavaScript, lancez le générateur interactif. Il crée un dossier dans le répertoire courant. Copiez le dossier vérifié dans `PLUGINS_DIR`. Consultez `packages/plugin-api` pour les types et `examples/plugins/seo` pour un exemple d’implémentation.

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

Pour Python, créez un dossier `title-check` avec ces deux fichiers. Son nom doit correspondre à `slug`. Choisissez un interpréteur disposant déjà des dépendances de l’extension.

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

Essayez un titre de deux lettres puis un titre plus long. Le premier enregistrement doit échouer avec `422`. Un hook avant enregistrement peut renvoyer des valeurs de remplacement pour `fields` et `meta`. Préservez les valeurs non concernées lors du remplacement. L’API contrôle `slug` et `status`. Gardez le hook rapide car il s’exécute dans la transaction d’enregistrement. Utilisez les [webhooks](api.md) pour les intégrations indépendantes après validation de la transaction.

## Empaqueter et approuver une version

1. Examinez le code avant l’empaquetage. La validation exécute le module. L’outil utilise `examples/plugins` par défaut. Précisez un autre dossier parent avec `--source`. Incluez explicitement les scripts et données supplémentaires dans `releaseFiles`. Gardez les identifiants hors de l’archive.

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. Pour les versions GitHub signées, vérifiez la somme de contrôle, l’émetteur et l’identité du workflow avant extraction. Renseignez le dépôt de confiance et la version. Exécutez les commandes dans le dossier des trois fichiers téléchargés.

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. Arrêtez le service et copiez le dossier vérifié. Avec `NODE_ENV=production`, indiquez les versions exactes approuvées dans `PLUGINS_DIR/approved.json`. Incluez uniquement les extensions vérifiées. Un tableau vide désactive toutes les extensions. La liste contrôle l’identité et la version. Réservez l’écriture au compte de déploiement.

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. Redémarrez, synchronisez, activez et testez un brouillon avant publication. Si un contrôle obligatoire configuré ne peut s’exécuter, l’enregistrement peut renvoyer `503`. Vérifiez le journal du service, la version approuvée, le secret partagé et l’interpréteur. Pour revenir en arrière, restaurez ensemble l’ancien dossier des extensions et les approbations, redémarrez et resynchronisez.

## Compatibilité des thèmes et extensions

Avant le déploiement, envoyez le manifeste complet à `POST /api/themes/check-compatibility` ou `POST /api/plugins/check-compatibility`. Le contrôle renvoie les versions et fonctions disponibles. En cas de `409 extension_incompatible`, corrigez les exigences ou choisissez une version compatible. Voici deux exemples pour un thème et une extension.

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "sdk": ">=1.0.0 <2.0.0",
    "capabilities": ["content", "i18n", "forms", "previewRoutes"]
  }
}
```

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "pluginApi": ">=1.2.0 <2.0.0",
    "capabilities": ["hooks", "python"]
  }
}
```

Utilisez les versions stables `x.y.z`. Les opérateurs acceptés sont `=`, `>`, `>=`, `<`, `<=`, `^` et `~`. Toutes les conditions séparées par des espaces doivent être satisfaites. Déclarez uniquement les fonctions nécessaires dans la liste de votre type.

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

Les anciens manifestes sans `requires` et les clés `mdhapsVersion` et `requires.mdhaps` restent acceptés. Lors de la mise à jour, déplacez la contrainte vers `requires.cms`, précisez les plages testées, augmentez la version de l’extension et actualisez `approved.json`. Vérifiez la synchronisation et l’enregistrement d’un brouillon en préproduction.
