# Building and switching themes

## Choose the frontend

A theme is a Next.js application plus a `theme.json` manifest. The site process serves the pages. The API reads the active manifest to validate features. Selecting a theme in the admin panel changes the configuration. Deploy the matching frontend and route traffic to it separately.

Set `MDHAPS_THEME=studio` for a new Studio site. The default is `default`. Sample data requires an empty database and configuration directory. Updates keep the selected theme. The installer checks the API theme and compares the running build with its manifest, including version, languages and blocks.

| Theme   | Location         | Local port | Page blocks                                                                                            |
| ------- | ---------------- | ---------- | ------------------------------------------------------------------------------------------------------ |
| Default | `themes/default` | `3010`     | `hero`, `features`, `text`, `gallery`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`, `cta` |
| Studio  | `themes/studio`  | `3012`     | `hero`, `service_grid`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`                       |

A `container` holds 1–12 sections in its `blocks` list. It can contain one more level of containers. Keep `hero` and `service_grid` at the top level. Use the same rules for translated pages.

Default includes a blog, content pages and search. Studio is a service catalog with specialist profiles and consultations. Both have ten interface languages. The dictionaries supply UI labels and the CMS supplies translated material. Check the [translation workflow](translations.md) when the interface switches language but an article stays in its original language.

## Run Default locally

Start with an initialized API on `8020`. Run these commands at the repository root after installing dependencies. Use an uppercase Windows drive letter. The package scripts choose webpack.

```bash
pnpm --filter @mdhaps/sdk build
pnpm --filter @mdhaps/theme-default dev
```

Publish a standard page, open its localized URL and check its title, links and media. Request `/api/theme-runtime` from the theme process. Its `theme`, `version`, `locales`, `reservedSlugs` and `pageBlocks` describe the actual build.

- Before building, set `NEXT_PUBLIC_API_URL` to the browser-facing origin without `/api`. The compiled browser code retains this value. After a change, rebuild the theme.
- At startup, set `MDHAPS_API_URL` to the server-side address including `/api`. Keep private addresses and credentials out of browser settings.
- For immediate updates in Default, set `THEME_REVALIDATE_URL` in the API to the theme’s `/api/revalidate` endpoint. Set the same private `REVALIDATE_SECRET` on both services. The API checks the neighboring runtime endpoint when publishing. See [configuration](configuration.md).

## Try Studio in isolation

The fastest repeatable demonstration uses disposable API installations. Activate the Python environment, install project dependencies and run these commands from the root. The test imports the example, runs a built theme and checks real pages in Chromium. It simulates profile responses.

```bash
pnpm --filter @mdhaps/codegen build
node examples/studio/types.mjs --check
pnpm --filter @mdhaps/theme-studio build
pnpm exec playwright install chromium
python examples/studio/smoke.py
```

For a persistent demo use an empty API installation on `8021` with its own database, configuration, uploads and secrets. Allow the browser origin in the API settings. Start Studio from the repository root in a separate terminal.

```powershell
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8021'
pnpm --filter @mdhaps/theme-studio build
$env:MDHAPS_API_URL = 'http://127.0.0.1:8021/api'
pnpm --filter @mdhaps/theme-studio start
```

Studio fetches content for each request. Point `THEME_RUNTIME_URL` on the API at `http://127.0.0.1:3012/api/theme-runtime`. Leave `THEME_REVALIDATE_URL` unset for this installation. Confirm the runtime response identifies Studio. Use the target administrator’s access token in `MDHAPS_TOKEN`. From `core/api`, run each preview command, inspect the plan and only then run its counterpart with `--apply`. This publishes six example records and 54 translations on a clean target.

```bash
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json --apply
python ../../examples/studio/translations.py --url http://127.0.0.1:8021
python ../../examples/studio/translations.py --url http://127.0.0.1:8021 --apply --set-source-ru
```

The `--set-source-ru` flag changes the default language of the entire site. Use it only for the demo with Russian originals. Set the shared minimum in `minimum_weeks` and the specialist in `specialist`. Use translatable `duration` for terms without a week count.

Check `/services/house` and `/specialists/vera`, switch to Arabic and test the consultation form in an isolated delivery environment. Omit `--content` on subsequent profile imports to avoid collisions with existing addresses.

## Develop and deploy a variant

1. Copy an existing theme into a new directory under `themes/`, excluding builds, dependencies and environment files. Use a unique package name and directory identifier. Update the manifest, runtime endpoint, scripts and port. Ensure the API can see the directory through `THEMES_DIR`.
2. Implement each declared block in the renderer, reserve the application’s fixed routes and update the dictionaries. Compare the result with the [visual editor](visual-editor.md). Generate types using the [API guide](api.md). Test a long translation on mobile, a missing translation and an unpublished linked record.
3. Verify a missing slug returns HTTP 404. Avoid `loading.tsx` above routes that call `notFound()` because streaming may already have sent HTTP 200. Keep draft preview responses out of public caches.
4. Back up the site. Deploy the new renderer on a spare port first, verify its capabilities, then switch settings and proxy routing together. Keep the prior build and configuration for rollback. A rejected publication can signal that the deployed renderer does not support a requested page block.

Both themes use the site's active languages among the ten built in. Check the unprefixed URL for the chosen primary language. If a translation is missing, check the original and `canonical`. Only available published versions belong in `hreflang`. Set `NEXT_PUBLIC_SITE_URL` to the public address. Compare titles and links before publishing a translation and after unpublishing it.

## Your first generated site

From the repository root choose a service agency `agency`, a publication `journal` or a catalog with inquiries `catalog`. Use a new directory. Add `--javascript` for JavaScript or `--no-tailwind` for plain CSS.

```bash
pnpm --filter create-cms-theme build
node packages/create-cms-theme/dist/index.js --defaults my-site --starter agency
cd my-site
pnpm install --ignore-workspace
pnpm dev
```

Visit `/ru/services` on port 3000. Local examples work without an API and inquiries are disabled. Stop the server. Use an empty test CMS with Redis and no mandatory review. In your shell set `MDHAPS_API_URL` ending in `/api` and a temporary administrator `MDHAPS_TOKEN`. Use HTTPS off localhost.

```bash
pnpm cms:check
pnpm cms:apply
```

The first command checks `theme.json`, permissions and conflicts without writing. The second creates models, translations and a form and publishes examples. Keep `.mdhaps-starter.json` out of Git for resuming or cleanup. Unset the token. Keep the API address and set `MDHAPS_SITE_URL` to the public origin.

```bash
pnpm lint
pnpm build
pnpm start
```

Pages render on demand. Save the old settings, clear `THEME_REVALIDATE_URL`, point `THEME_RUNTIME_URL` at `/api/theme-runtime` on the new build and restart the API before activation. Route `/api/public/forms/` directly to the API via a trusted proxy for per-IP limits.

Publish a service with a new slug. For a journal check `/ru/articles`, for a catalog check `/ru/products`. Test language switching on a phone, title and `canonical`, a 404 and delivery of an inquiry. Place the manifest in `themes/my-site/` on the API host, activate the theme and route traffic to the tested process. On upgrade bump the manifest version and repeat the check before switching.

To clean up on the same test site temporarily restore the token and run `pnpm cms:remove`. Review skipped items. Edited and referenced entries, models, languages, the form and inquiries are retained. Prepare your own home page before removing examples.
