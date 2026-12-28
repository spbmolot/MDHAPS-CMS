# Imports and sandbox

## Prepare the export

Back up the site and run `init_db.py` for migration `028`. Open `/transfer` with `content:write`. For each UTF-8 upload the combined limits are 8 MiB, 1,000 source records including skipped rows and 120,000 characters per field. Split larger exports by date or API page. The legacy API without `migration: true` accepts up to 2 MiB and 200 records.

Export only content you can share. Remove secrets and personal data before upload. The wizard detects the format from the structure and skips recognized private, password-protected and system records. Avoid mixed formats, XML DTDs and entity declarations. Find the new samples in `examples/migration/`.

| Source | What to save | Sample |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | Tools → Export. Choose posts or pages in XML. | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | Save the JSON response with `type`, `link`, `title.rendered` and `content.rendered`. | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | Use `data.posts` or `db[0].data.posts`. HTML takes priority. Check simplified Lexical, Mobiledoc and text for missing cards. | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | Save `data` for `node--article` or `node--page` with `attributes.body` and `path.alias`. Prefer processed text. | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | Use `data` from `/api/index.php/v1/content/articles` with `attributes.text` or `introtext` and `fulltext`. Include only public articles. | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | Use `items` with `content_html` or `content_text`, RSS `item` with `content:encoded`, or Atom `entry` with `content`. Check summary fallbacks and inferred titles. | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | Provide `title` and `body` or `content`. Use a CSV header, a JSON array or an `items` wrapper. Include the old `url` when available. | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## Optional WordPress export by command line

From `core/api`, replace the example address with the public site root. Only public, unprotected posts and pages over HTTPS on port 443 are supported. Logins, proxies and redirects are unsupported.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

After an interruption, repeat the same command with `--resume`. Use a fresh directory for different filters or data. Select `--types posts pages`, a UTC range such as `--after 2024-01-01 --before 2025-01-01` or a cap such as `--limit 500`. See `--help`. For content, select one or more `part-*.json` files from the same run. The wizard combines them in numerical order. The entire selection must fit within 8 MiB and 1,000 records.

With `--media`, the tool can save JPEG, PNG, WebP and GIF images from the same site's `wp-content/uploads` for `img src` and `featured_media`. Each file is limited to 8 MiB and 25 MP. Use `--media-limit` for 1–1,000 URLs. Keep `media-map.json` and `media/` together.

## Review and import

1. Check the sanitized HTML, warnings and required fields. Make sure the title and body are not empty. Scripts, unsupported markup and unsafe links are removed.
2. Review Cyrillic transliteration and reserved slugs. Choose an available name for conflicts. The wizard never overwrites existing content.
3. Previously imported items are skipped even after renaming. For WordPress WXR and CLI exports, the site address and record ID form a stable key when both are present. Matching otherwise uses the old absolute URL or a fingerprint when it is missing. Compare `changed` items manually.
4. To copy matched images, select the entire export folder separately and confirm the upload with `media:write:own`. The server never fetches remote URLs. Canceling the import leaves uploaded files in the shared library.
5. Import selected drafts in batches of 50. If the destination changes, preview again. For Default, links by URL to selected and previously imported content map to `/blog/slug` for posts and `/slug` for pages. Check other links manually.
6. Download the URL report as CSV or JSON. Verify drafts and publish separately before setting up redirects. Check custom themes and Studio separately. Studio pages require `blocks` and Studio has no blog.

Plan separately for files, users, themes, comments, translations and settings. None migrate automatically.

## Stage selected edits

In `/sandbox` narrow the selection to 1–1,000 records. Create a copy, edit fields or blocks, compare changed paths and preview. Connected Studio services can still reflect live data. This copy covers selected content and is unsuitable as a full server backup.

Approve changes, review the destination addresses and apply only the selected items with `content:publish`. Published records update on the site and drafts remain drafts. Resolve conflicts with the current version before retrying. Removing the sandbox does not undo applied changes. Use [revision history](content.md) to roll back.
