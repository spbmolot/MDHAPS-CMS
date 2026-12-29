# MDHAPS

[English](README.md) · [Русский](README.ru.md) · [MIT](LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** combines a FastAPI content API with a Next.js editorial workspace and two themes, Default and Studio. Run a single publication or manage separate client installations.

**Manual** · [English](docs/en/README.md) · [Русский](docs/ru/README.md) · [العربية](docs/ar/README.md) · [Deutsch](docs/de/README.md) · [Español](docs/es/README.md) · [Français](docs/fr/README.md) · [हिन्दी](docs/hi/README.md) · [日本語](docs/ja/README.md) · [Português](docs/pt/README.md) · [中文](docs/zh/README.md)

[Read the manual](docs/en/README.md) · [Server installation](docs/en/production.md) · [Release archives](docs/en/releases.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

**New in 1.9.0.** The [load rehearsal](docs/en/seo.md) measures 32 and 64 editors, publishing and queue recovery. The [read-only upgrade check](docs/en/releases.md) reports incompatible extensions before migration.

**New in 1.8.0.** The [theme generator](docs/en/themes.md) creates a service agency, a publication or a catalog with inquiries. The CMS checks extension compatibility before installation.

## Download MDHAPS 1.9.0

[Windows ZIP](https://github.com/spbmolot/MDHAPS-CMS/releases/download/v1.9.0/mdhaps-1.9.0.zip) · [Linux tar.gz](https://github.com/spbmolot/MDHAPS-CMS/releases/download/v1.9.0/mdhaps-1.9.0.tar.gz) · [Offline manual in ten languages](https://github.com/spbmolot/MDHAPS-CMS/releases/download/v1.9.0/mdhaps-1.9.0-docs.zip) · [Checksums and release notes](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v1.9.0)

Both system archives contain the same source code and installation scripts. [Verify the download](docs/en/releases.md) before extracting it. Installation requires an internet connection. To read the manual offline, extract the entire documentation archive and open `index.html`.

## Run locally

For local development, use Node.js 24.24.0, pnpm 8.15.0, Python 3.12 and Docker with Compose for Redis. On Windows open PowerShell at a path with an uppercase drive letter. If you have a source archive, extract it, enter the `mdhaps-1.9.0` directory and skip the first two commands.

```sh
git clone --branch v1.9.0 https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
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
