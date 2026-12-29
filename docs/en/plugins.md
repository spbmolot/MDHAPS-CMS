# Developing and deploying plugins

## Start with two examples

The separate `core/plugin-host` process loads JavaScript and Python modules and serves requests from the API. Loaded modules execute with the service account’s rights. Review the source and dependencies before starting the service. Use a test site with the standard `post` content type.

1. At the repository root install dependencies and activate the Python environment. In a private terminal generate a random `PLUGIN_HOST_SECRET` for the lab, for example with the command below. Pass the resulting value to both processes through their environments. Do not commit or log the secret.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. Set `PLUGIN_HOST_URL=http://127.0.0.1:8030` in the API environment. Restart the API after configuring both values. If the site runs without plugins, leave both plugin variables unset. See [configuration](configuration.md).
3. Use a fresh directory for the two reviewed examples. Run the following PowerShell commands from the root with `PLUGIN_HOST_SECRET` already set in this terminal. Choose an unused directory on subsequent runs.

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

4. In another terminal check `GET http://127.0.0.1:8030/health`. As an administrator, open Plugins, select Sync with server, then enable `seo` and `reading-time`. Reload the admin panel to refresh capabilities. Repeat the service restart and synchronization whenever plugin files change.

## Check the result

- Save a draft with a title and a paragraph in `body`. Leave `meta_title` and `meta_description` blank. The SEO plugin fills the empty fields and preserves manually entered text. After configuring `siteUrl`, request `GET /api/ext/seo/sitemap.xml` through the CMS API. Confirm that no draft address appears.
- The Python example writes `meta.reading_minutes`. Set `maxWords` to a small positive value and try saving a longer post. Expect a validation error and the previous version to remain unchanged. Set the limit back to zero.
- The estimate endpoint requires an editor session. In Bash set `MDHAPS_TOKEN` to the user access token obtained as described in the [API guide](api.md). At the default speed the result contains three words and one minute.

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## Example catalog

The `examples/plugins` directory holds the reviewed examples below. Each folder has a `README.md` with installation steps, settings and limits. Copy the folders you need to `PLUGINS_DIR`, then restart the service, synchronize and enable them as described above. Buttons in the editors and the media library appear after the admin panel reloads and require editor rights. Python examples run with the interpreter from `PLUGIN_PYTHON`.

| Plugin              | Runtime    | Where it works                                    | What it does                                                                                                                                                       |
| ------------------- | ---------- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `ai-assistant`      | JavaScript | Content editor, Translation editor, Media library | Suggests translations, rewrites, SEO and Open Graph text and image descriptions through Ollama or an OpenAI-compatible API. A person reviews and saves the result. |
| `atom`              | JavaScript | `GET /api/ext/atom/feed.xml`                      | Serves an Atom 1.0 feed with the 20 latest published posts.                                                                                                        |
| `brand-dictionary`  | JavaScript | Content editor                                    | Checks the text against preferred brand terms without changing the draft.                                                                                          |
| `image-palette`     | JavaScript | Media library                                     | Finds the two most frequent colors of an image and copies them as HEX codes.                                                                                       |
| `indexnow`          | JavaScript | After publishing, updating and unpublishing       | Tells search engines through IndexNow the address of a post that changed.                                                                                          |
| `json-feed`         | JavaScript | `GET /api/ext/json-feed/feed.json`                | Serves a JSON Feed 1.1 feed with the 20 latest published posts.                                                                                                    |
| `json-ld`           | JavaScript | `GET /api/ext/json-ld/post/:slug`                 | Serves schema.org Article markup in JSON-LD for one published post: headline, dates, author and image.                                                             |
| `markdown-export`   | Python     | Content editor                                    | Downloads the current article as Markdown without saving changes.                                                                                                  |
| `photo-redaction`   | JavaScript | Media library                                     | Covers selected areas with opaque black rectangles on a new PNG copy.                                                                                              |
| `photo-studio`      | JavaScript | Media library                                     | Creates a 16:9 cover, a square thumbnail and a WebP copy in the media library.                                                                                     |
| `reading-time`      | Python     | On save, `POST /api/ext/reading-time/estimate`    | Writes `meta.reading_minutes` for posts and can enforce a word limit.                                                                                              |
| `rss`               | JavaScript | `GET /api/ext/rss/feed.xml`                       | Serves an RSS 2.0 feed with the 20 latest published posts.                                                                                                         |
| `seo`               | JavaScript | On save, `GET /api/ext/seo/sitemap.xml`           | Fills empty `meta_title` and `meta_description` fields of posts and serves the sitemap.                                                                            |
| `text-stats`        | JavaScript | Content editor                                    | Counts words or characters in each text field without changing the draft.                                                                                          |
| `translation-check` | Python     | Translation editor                                | Finds numbers and placeholders missing from each translated field.                                                                                                 |
| `typographer`       | Python     | Content editor                                    | Previews Russian quotation marks and em dashes without editing the source.                                                                                         |
| `utm-builder`       | JavaScript | Content editor                                    | Builds campaign links with UTM tags without changing the draft.                                                                                                    |
| `watermark`         | JavaScript | Media library                                     | Saves a signed WebP copy in the media library and keeps the original unchanged.                                                                                    |

## Write a plugin

For a JavaScript starter, run the interactive generator. It creates a new directory in the current working directory. Copy the reviewed directory to `PLUGINS_DIR`. Inspect `packages/plugin-api` for types and `examples/plugins/seo` for an implementation.

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

For Python, create a folder named `title-check` with these two files. The name of the folder must match `slug`. Choose an interpreter that already has the plugin’s dependencies.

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

Test a two-letter title and a longer title. The first save should fail with `422`. A before-save hook can return replacements for `fields` and `meta`. Preserve unrelated values when returning a replacement. The API owns `slug` and `status`. Keep the hook short since it executes inside the save transaction. Use [webhooks](api.md) for independent integrations after commit.

## Package and approve a version

1. Review the source before packaging. Validation executes the module. By default the tool uses `examples/plugins`. Specify another parent directory with `--source`. Include extra scripts and data explicitly in `releaseFiles`. Keep credentials outside the archive.

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. For signed GitHub releases, verify the checksum, issuer and workflow identity before unpacking. Substitute the trusted repository and version. Run in the directory with the three downloaded files.

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. Stop the service and copy the verified folder. With `NODE_ENV=production`, list exact approved versions in `PLUGINS_DIR/approved.json`. Only include reviewed plugins. An empty array disables all plugins. The list checks identity and version, so restrict write access to the deployment account.

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. Restart, synchronize, enable and test a draft before publishing. If a configured mandatory check cannot run, saving can return `503`. Check the service log, approved version, shared secret and interpreter. To roll back, restore the previous plugin directory and approvals together, restart and synchronize again.

## Theme and extension compatibility

Before deployment send the entire manifest to `POST /api/themes/check-compatibility` or `POST /api/plugins/check-compatibility`. The check returns versions and capabilities. For `409 extension_incompatible` correct the requirements or select a compatible build. These are sample requirements for a theme and a plugin.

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

Use stable `x.y.z` versions. Supported operators are `=`, `>`, `>=`, `<`, `<=`, `^` and `~`. All space-separated conditions must hold. Declare only required capabilities from the list for your type.

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

Legacy manifests without `requires`, `mdhapsVersion` and `requires.mdhaps` are still accepted. When upgrading move the constraint to `requires.cms`, add tested ranges, bump the plugin version and update `approved.json`. Test synchronization and saving a draft on staging before deployment.
