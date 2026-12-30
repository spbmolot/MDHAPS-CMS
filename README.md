# MDHAPS

[English](README.md) · [Русский](README.ru.md) · [MIT](LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** combines a FastAPI content API with a Next.js editorial workspace and two themes, Default and Studio. Run a single publication or manage separate client installations.

**Manual** · [English](docs/en/README.md) · [Русский](docs/ru/README.md) · [العربية](docs/ar/README.md) · [Deutsch](docs/de/README.md) · [Español](docs/es/README.md) · [Français](docs/fr/README.md) · [हिन्दी](docs/hi/README.md) · [日本語](docs/ja/README.md) · [Português](docs/pt/README.md) · [中文](docs/zh/README.md)

[Read the manual](docs/en/README.md) · [Server installation](docs/en/production.md) · [Release archives](docs/en/releases.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

**`1.9.1` has not been published. Use an isolated test copy only. Keep the previous code, back up the data and test rollback before upgrading.**

The `maintenance/1.9` branch supports the transition to 2.0. Version `1.9.1` keeps database revision `031` from `1.9.0`. Before testing 2.0, pause writes, keep a copy of the 1.9.1 code and [verify the backup](docs/en/recovery.md). Restore it with that code in a separate empty environment. Check publications, enquiries and media files before reopening the site.

**New in 1.9.0.** The [load rehearsal](docs/en/seo.md) measures 32 and 64 editors, publishing and queue recovery. The [read-only upgrade check](docs/en/releases.md) reports incompatible extensions before migration.

**New in 1.8.0.** The [theme generator](docs/en/themes.md) creates a service agency, a publication or a catalog with inquiries. The CMS checks extension compatibility before installation.

## MDHAPS 1.9.1

Windows — `mdhaps-1.9.1.zip` · Linux — `mdhaps-1.9.1.tar.gz` · Manual — `mdhaps-1.9.1-docs.zip`

Both system archives contain the same source code and installation scripts. [Verify the download](docs/en/releases.md) before extracting it. Installation requires an internet connection. To read the manual offline, extract the entire documentation archive and open `index.html`.

## Run locally

Use Node.js 24.24.0, pnpm 8.15.0, Python 3.12 and Docker with Compose for Redis. On Windows open PowerShell at a path with an uppercase drive letter. Verify the local archive checksum and extract it into a new directory. Start in its parent directory. Check that `package.json` reports `1.9.1`.

```sh
cd mdhaps-1.9.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

Enter your own administrator email and password when prompted. The installer creates the Python environment, installs packages from the workspace lockfile, sets up local configuration and applies database migrations. Use the [automation guide](docs/en/installation.md) for `node install.js --yes`, an existing Redis or PostgreSQL. Keep all secrets out of Git.

| Service                        | Local address                                  |
| ------------------------------ | ---------------------------------------------- |
| Administration                 | [http://127.0.0.1:3011](http://127.0.0.1:3011) |
| Default theme                  | [http://127.0.0.1:3010](http://127.0.0.1:3010) |
| API health                     | [Health](http://127.0.0.1:8020/api/health)     |
| Interactive API in development | [OpenAPI](http://127.0.0.1:8020/docs)          |

## Where to start

- [Publish your first page](docs/en/first-site.md) or start with a kit in the [visual editor](docs/en/visual-editor.md). Each kit creates three drafts. Nest sections in containers, adjust columns for phones and tablets, and preview global styles before applying them to the whole site.
- [Import posts and pages](docs/en/transfer.md) from a verified WordPress site or a public RSS, Atom or JSON Feed on a site you control. You can also import [export files](examples/migration/README.md) from WordPress, Ghost, Drupal and Joomla. Review images privately, resolve URL conflicts and create drafts before publishing.
- Add [forms](docs/en/forms.md), [search](docs/en/search.md) and [analytics](docs/en/analytics.md). Search needs Meilisearch. Analytics needs ClickHouse.
- Review [translations](docs/en/translations.md), check [links and SEO](docs/en/seo.md) and manage [client sites](docs/en/fleet.md).
- Connect a [headless client](docs/en/api.md), create [themes](docs/en/themes.md) and add [plugins](docs/en/plugins.md).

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

Before updating, [back up and test recovery](docs/en/recovery.md). Upgrade the API, admin and active theme together and apply revision `031` with `init_db.py`. Existing pages remain readable. From `core/api` run `python -m scripts.block_identity` to inspect legacy sections without writing changes. Review unmatched translations [before applying the plan](docs/en/translations.md).

## Community and licensing

MDHAPS is free to use under the [MIT license](LICENSE), including commercially. Preserve its copyright and license notice when distributing copies or substantial portions. Dependencies retain their own terms. See [attribution and source repositories](THIRD_PARTY_NOTICES.md).

[Contribute](CONTRIBUTING.md) · [Report a security issue privately](SECURITY.md) · [Translate the manual](docs/en/localization.md)
