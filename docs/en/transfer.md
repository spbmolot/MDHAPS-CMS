# Imports and sandbox

**`2.0.0-beta.3` has not been published. Use an isolated test copy only. Keep the previous code, back up the data and test rollback before upgrading.**

[MDHAPS 2.0.0-beta.3](releases.md) verifies control of the source site before importing by domain and keeps images private during review. Install the API and admin panel from the same release.

Back up the site and apply migrations through `032` with `init_db.py`. Open `/transfer` with `content:write`. Domain imports additionally require `settings:manage` and Redis. Staging images from files also requires Redis.

## Who may migrate content

Migrate your own site or act on instructions from its owner. Agree on sources, destination, content, images and retention with the client. A domain check establishes technical control. Check author permissions and license terms separately. Respect logins, CAPTCHAs, access restrictions and bans on automated downloads.

Confirm your authority only if you can make the following statement.

> I have permission to transfer the selected content and images and to process any personal data they contain. I have checked the source terms and the scope of my instructions.

The migration runs on your MDHAPS installation. Store exports and reports outside Git and public directories. Exclude passwords, keys, payment details, customer lists and unnecessary personal information. Check photo captions and metadata too. Limit access to those performing the migration. Delete copies when you no longer need them.

## Import by domain

Enter `example.org` or the full installation URL, such as `https://example.org/blog`. Confirm your authority and choose one verification method. Copy the exact values from the wizard. In the table, `<base>` stands for the installation URL, `<host>` for the hostname and `<token>` for the issued code. You have 15 minutes and five attempts. Allow time for DNS or the site cache to refresh before retrying.

| Method | What to do at the source |
| --- | --- |
| `dns` | Create a TXT record at `_mdhaps.<host>` with the value `mdhaps-site-verification=<token>`. |
| `file` | Place a text file in `<base>/.well-known/` using the exact name and contents supplied by the wizard. |
| `meta` | Insert `<meta name="mdhaps-site-verification" content="<token>">` in the `<head>` of the installation home page. |
| `wordpress` | Download `mdhaps-ownership.php` from the wizard, place it in `wp-content/plugins/` and activate it. Enter the code in Settings → MDHAPS. Check `<base>/wp-json/mdhaps/v1/ownership`. |
| `api` | Serve `{"proof":"<token>"}` at `<base>/.well-known/mdhaps-verification.json`. |

Start verification. Until it succeeds, the wizard requests only the proof of control. Request a new code if yours expires. Keep passwords, API keys and DNS access to yourself. Only place a code you personally requested for this installation.

Serve the file as `text/plain` and the API response as `application/json`. In MDHAPS Ownership, paste only the code and click `Publish for 15 minutes`. To withdraw it, click `Revoke` or deactivate the plugin. Start the scan within 15 minutes of receiving the code. The wizard verifies control again before downloading. For a feed, the entire document must fit within 8 MiB and 1,000 entries even if you choose fewer items.

After verification, check the detected source. Choose a limit of 1–1,000 public WordPress posts and pages or select one public RSS, Atom or JSON Feed. Enter the feed path from the domain root within the installation, such as `/blog/feed/`, without a query or fragment. Automatic image downloads are available for WordPress only. If detection fails, check the path or upload an authorized export manually. Wait until the scan finishes, then remove the verification value and deactivate the temporary plugin.

In the WordPress wizard, `wp_type` selects posts (`posts`), pages (`pages`) or both (`both`, the default). With both selected, they alternate within the combined limit. For each type check the reported total, included, skipped and remaining items in `wp_counts` (`total`, `included`, `skipped`, `remaining`). For the rest, select one type or export date ranges with the CLI. Omit this option for feeds.

The wizard uses public HTTPS on port 443, validates addresses, rejects internal networks, logins and redirects, and respects `robots.txt`. Scans allow one request per second per host, up to 240 requests in five minutes. Reduce the selection if you hit a limit. If the site prohibits downloading, request an export from the owner.

## Move a large WordPress site in batches

Choose the WordPress batch option in Imports. Verify the exact installation, including its path. Select posts, pages or both. Images require `media:write:own`. Start with the inventory. The wizard reads up to 100,000 public items in batches of 1 to 50 without creating drafts.

Review the list and explicitly confirm draft creation. Only this step copies images into the library. Uploaded files may have public URLs before publication. The worker saves each batch and its checkpoint together. You can close the tab.

Each proof allows 240 requests including ownership and site policy checks. Verify the same address again after 15 minutes or when the quota runs out. A new challenge replaces the previous session. After a network interruption or a server restart, reopen the job and resume from the last committed batch. If the source list changed, run a new comparison.

After a pause, the wizard selects the last verification method from the job log and issues a fresh code. The source site owner publishes the code and can revoke it. The link to the WordPress plugin settings does not transmit the code. Click the verification button. Once verification succeeds, the wizard resumes inventory or comparison. Creating drafts still requires separate confirmation.

Before launch, compare the source, the last import and the current draft. Editor changes are preserved. Review conflicts, missing entries and unavailable files. Cancelling keeps files and distinguishes untouched drafts from edited ones. The owner must separately approve publication and domain cutover.

Download the item, link and image ledger `report.csv`, the address map `redirects.csv` and the batch summary `summary.json`. Check the map for loops, chains and missing destinations. It indicates potential 404s. To verify actual HTTP responses after publication, save the map under the indicated name, substitute your site for the example and run the following command from `core/api`.

```bash
python -m scripts.wp_redirects --origin https://www.example.org --input redirects.csv --output result.csv --offset 0 --limit 100
```

The command checks up to 500 rows per run at most once per second without following redirects. For the next slice, change `--offset` and choose a new output file. Rolling back migration `030` removes the ledger and checkpoints. Back up first.

## Temporary copies

Redis keeps one private workspace per account for 30 minutes from verification or creation for a file upload. Starting a new workspace replaces the previous one. Canceling or letting it expire clears the temporary copy. Previously created drafts and media remain. Restrict access to Redis on your server. Snapshots and backups may retain copies longer. Set a retention period for them too.

The workspace holds up to 100 private images totaling 32 MiB, each at most 8 MiB and 25 MP. It accepts static JPEG, PNG, WebP and GIF files and strips metadata.

The audit log records the method, host, operation ID, events and counts. Verification codes and article text are excluded. Restrict access to the log, including any proxy logs.

## Prepare the export

For a local file, confirm your rights before preview. In the API, both `/api/transfer/preview` and `/api/transfer/apply` require `rights: true`, even for older clients. Only send `confirm: true` to apply the reviewed selection. See `examples/migration/README.md` for request examples.

For each UTF-8 upload the combined limits are 8 MiB, 1,000 source records including skipped rows and 120,000 characters per field. Split larger exports by date or API page. The legacy API without `migration: true` accepts up to 2 MiB and 200 records.

The server installers set a 12 MiB request body limit in Nginx and IIS. When you upload local files, escaping quotes and line breaks in JSON adds bytes. If the server rejects the request because of its size, split the export into smaller parts even if the file fits within 8 MiB.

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
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

Each run, including `--resume`, requires `--confirm-rights` and `--verify`. Use one of the five methods above. Place the new code as instructed, then press Enter within 15 minutes. Remove the code after the export. Use a private output folder outside Git and the web root. During a long export the tool rechecks the code and `robots.txt` every five minutes. For exports longer than 15 minutes, use a method that keeps the code available, such as a file.

After an interruption, repeat the same command with `--resume`. Use a fresh directory for different filters or data. Select `--types posts pages`, a UTC range such as `--after 2024-01-01 --before 2025-01-01` or a cap such as `--limit 500`. See `--help`. For content, select one or more `part-*.json` files from the same run. The wizard combines them in numerical order. The entire selection must fit within 8 MiB and 1,000 records.

With `--media`, the tool can save JPEG, PNG, WebP and GIF images from the same site's `wp-content/uploads` for `img src` and `featured_media`. Each file is limited to 8 MiB and 25 MP. Use `--media-limit` for 1–1,000 URLs. Keep `media-map.json` and `media/` together.

## Review and import

1. Check the sanitized HTML, warnings and required fields. Make sure the title and body are not empty. Scripts, unsupported markup and unsafe links are removed.
2. Review Cyrillic transliteration and reserved slugs. Choose an available name for conflicts. The wizard never overwrites existing content.
3. Previously imported items are skipped even after renaming. For WordPress WXR and CLI exports, the site address and record ID form a stable key when both are present. Matching otherwise uses the old absolute URL or a fingerprint when it is missing. Compare `changed` items manually.
4. For images you need `media:write:own`. For a file import, select the full export folder separately. Review the matched images before confirming draft creation. Images added to the library become publicly accessible by URL even while the text is a draft.
5. Import selected drafts in batches of 50. If the destination changes, preview again. For Default, links by URL to selected and previously imported content map to `/blog/slug` for posts and `/slug` for pages. Check other links manually.
6. Download the URL report as CSV or JSON. Verify drafts and publish separately before setting up redirects. Check custom themes and Studio separately. Studio pages require `blocks` and Studio has no blog.

Plan separately for other files, accounts, themes, plugins, comments, translation links and settings.

## Revoking permission or reporting a rights issue

If you hold the rights, contact the operator of the destination site privately. Include the original and copied URLs, the material in question, your authority, the action requested and a safe reply address. Keep personal records and passwords out of public issues.

The operator should publish a contact method, stop the transfer, cancel the temporary copy, ask the source administrator to remove the code and revoke access if necessary. Restrict access to the disputed pages, images and cached copies during review. Check the authorization, licenses and relevant log entries. Document the outcome, correct or remove the affected copies and reply privately. Removing the code alone cannot reverse an import.

## Stage selected edits

In `/sandbox` narrow the selection to 1–1,000 records. Create a copy, edit fields or blocks, compare changed paths and preview. Connected Studio services can still reflect live data. This copy covers selected content and is unsuitable as a full server backup.

Approve changes, review the destination addresses and apply only the selected items with `content:publish`. Published records update on the site and drafts remain drafts. Resolve conflicts with the current version before retrying. Removing the sandbox does not undo applied changes. Use [revision history](content.md) to roll back.
