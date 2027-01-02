# MDHAPS

[English](README.md) · [Русский](README.ru.md) · [MIT](LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** combines a FastAPI content API with a Next.js editorial workspace and two themes, Default and Studio. Run a single publication or manage separate client installations.

**Manual** · [English](docs/en/README.md) · [Русский](docs/ru/README.md) · [العربية](docs/ar/README.md) · [Deutsch](docs/de/README.md) · [Español](docs/es/README.md) · [Français](docs/fr/README.md) · [हिन्दी](docs/hi/README.md) · [日本語](docs/ja/README.md) · [Português](docs/pt/README.md) · [中文](docs/zh/README.md)

[Read the manual](docs/en/README.md) · [Server installation](docs/en/production.md) · [Release archives](docs/en/releases.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## MDHAPS 2.0.0-rc.1

The Windows and Linux installers now deploy Default or Studio. For a fresh local Studio site run `node install.js --theme studio` in a clean project copy. Studio listens on port `3012`. On a server select `MDHAPS_THEME=studio`. Setup creates six entries and 54 translations. Updates keep the theme and your edits.

Upgrading from 1.9.1 or beta 2 requires migration `032`. Allow time and disk space for indexing tags across existing posts and published translations. Test [backup recovery](docs/en/recovery.md) before [upgrading](docs/en/production.md). See the [mixed load test](docs/en/seo.md) and the [WordPress transfer drill](tests/load/wordpress.md). There is no schema change from beta 3.

This preview is for an isolated site copy. The [launch report](docs/en/seo.md) brings together import, translation, submission, approval, queue, theme and plugin checks. A super administrator can document restore tests and exceptions approved by the owner. Read the [upgrade and rollback guide](docs/en/releases.md) for the paths from 1.3.1 and 1.9.1.

[Download 2.0.0-rc.1 for Windows and Linux, the offline manual and checksums](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v2.0.0-rc.1). Use the [latest stable release](https://github.com/spbmolot/MDHAPS-CMS/releases/latest) for production. Test upgrades on a separate database and file copy after verifying that you can restore them.

## Run locally

Use Node.js 24.24.0, pnpm 8.15.0, Python 3.12 and Docker with Compose for Redis. On Windows use an uppercase drive letter in PowerShell. Run the following commands inside the candidate source directory or the extracted `mdhaps-2.0.0-rc.1` archive.

```sh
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
| Studio theme                   | [http://127.0.0.1:3012](http://127.0.0.1:3012) |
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
