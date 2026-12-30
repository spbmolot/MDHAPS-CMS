# MDHAPS at a glance

**`2.0.0-rc.1` has not been published. Use an isolated test copy only. Keep the previous code, back up the data and test rollback before upgrading.**

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** combines a FastAPI content API with a Next.js editorial workspace and two themes, Default and Studio. Run a single publication or manage separate client installations.

[Read the manual](README.md) · [Server installation](production.md) · [Release archives](releases.md) · [Third-party notices](../../THIRD_PARTY_NOTICES.md)

## Run locally

Use Node.js 24.24.0, pnpm 8.15.0, Python 3.12 and Docker with Compose for Redis. On Windows open PowerShell at a path with an uppercase drive letter. Verify the local archive checksum and extract it into a new directory. Start in its parent directory. Check that `package.json` reports `2.0.0-rc.1`.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

Enter your own administrator email and password when prompted. The installer creates the Python environment, installs packages from the workspace lockfile, sets up local configuration and applies database migrations. Use the [automation guide](installation.md) for `node install.js --yes`, an existing Redis or PostgreSQL. Keep all secrets out of Git.

| Service                        | Local address                                  |
| ------------------------------ | ---------------------------------------------- |
| Administration                 | [http://127.0.0.1:3011](http://127.0.0.1:3011) |
| Default theme                  | [http://127.0.0.1:3010](http://127.0.0.1:3010) |
| API health                     | [Health](http://127.0.0.1:8020/api/health)     |
| Interactive API in development | [OpenAPI](http://127.0.0.1:8020/docs)          |

## Where to start

- [Publish a first page](first-site.md), build layouts in the [visual editor](visual-editor.md) and review [translations](translations.md).
- Add [forms](forms.md), [search](search.md) and [analytics](analytics.md). Search needs Meilisearch. Analytics needs ClickHouse.
- Check [links and SEO](seo.md), [move content](transfer.md) and manage [client sites](fleet.md).
- Connect a [headless client](api.md), create [themes](themes.md) and add [plugins](plugins.md).

## Build and verify

From a checkout with dependencies installed, use Python 3.12 on your PATH. `pnpm docs:build` creates the searchable offline manual in `dist/docs/index.html`. The source archive is built from committed files in `HEAD`.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

## Upgrading to MDHAPS 2.0.0-rc.1

Upgrading from `1.3.1` to `2.0.0-rc.1` requires migration `032`. Update the API, admin and active theme together. PostgreSQL changes how it compares translations. The migration leaves existing pages untouched. See [translation checks](translations.md).

When upgrading from 1.9.1 or `2.0.0-beta.2`, migrate the database from `031` to `032`. The release candidate bundles Default and Studio with the CMS and API range `>=1.8.0 <2.1.0`. Compatibility checks use the `2.0.0` contract. Repeat the [preflight check](releases.md) for your own themes and plugins.

The `maintenance/1.9` branch provides `1.9.1` with backup file verification and database revision `031`. Keep its code with the site backup. Upgrades from `2.0.0-beta.3` stay at revision `032`. Restore matching code and data together when rolling back.

Use isolated copies to assess the candidate. Stable 2.0 requires permission from each owner and 30 days of observation per project. Check enquiries and CRM on a services site, review and publishing at a publication, and import and search in a catalogue. Resolve critical issues, data loss and unexplained discrepancies before release. The 1.x support period is still open.

Before updating an existing site, [back it up and test restoration](recovery.md). [Update the server](production.md) with the API, admin panel and active theme from the same release. Upgrading from `1.0.1` to `1.2.0` moves the database from revision `027` to `028`. The new table records which drafts came from each source. Downgrading the schema removes this history but keeps the drafts and uploaded files.

Upgrading from `1.2.0` to `1.3.1` keeps the database at revision `028`. Refresh the API dependencies from `core/api/requirements.txt` to install `dnspython`. Update custom import clients to send `rights: true` for preview and import, and `confirm: true` when creating drafts after review.

Try a page kit in the [visual editor](visual-editor.md). Saving global styles affects the entire theme immediately. The [import wizard](transfer.md) lets you review addresses and create drafts for separate publication.

## Community and licensing

MDHAPS is free to use under the [MIT license](../../LICENSE), including commercially. Preserve its copyright and license notice when distributing copies or substantial portions. Dependencies retain their own terms. See [attribution and source repositories](../../THIRD_PARTY_NOTICES.md).

[Contribute](contributing.md) · [Report a security issue privately](security.md) · [Translate the manual](localization.md)
