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
