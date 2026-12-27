# MDHAPS

[English](README.md) · [Русский](README.ru.md) · [MIT](LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** combines a FastAPI content API with a Next.js editorial workspace and two themes, Default and Studio. Run a single publication or manage separate client installations.

**Manual** · [English](docs/en/README.md) · [Русский](docs/ru/README.md) · [العربية](docs/ar/README.md) · [Deutsch](docs/de/README.md) · [Español](docs/es/README.md) · [Français](docs/fr/README.md) · [हिन्दी](docs/hi/README.md) · [日本語](docs/ja/README.md) · [Português](docs/pt/README.md) · [中文](docs/zh/README.md)

[Read the manual](docs/en/README.md) · [Server installation](docs/en/production.md) · [Release archives](docs/en/releases.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Run locally

Use Node.js 24.24.0, pnpm 8.15.0, Python 3.12 and Docker with Compose for Redis. On Windows open PowerShell at a path with an uppercase drive letter. If you have a source archive, extract it and skip the first two commands.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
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

- [Publish a first page](docs/en/first-site.md), build layouts in the [visual editor](docs/en/visual-editor.md) and review [translations](docs/en/translations.md).
- Add [forms](docs/en/forms.md), [search](docs/en/search.md) and [analytics](docs/en/analytics.md). Search needs Meilisearch. Analytics needs ClickHouse.
- Check [links and SEO](docs/en/seo.md), [move content](docs/en/transfer.md) and manage [client sites](docs/en/fleet.md).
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

For an existing site, [back up and rehearse restoration](docs/en/recovery.md) before updating. Upgrading from MDHAPS `1.0.0` to `1.0.1` moves the database schema from revision `026` to `027`. Upgrading from `1.0.1` to `1.1.0` does not change the schema, which stays at revision `027`. Changes to block styling alone no longer mark translations as outdated. The development launcher does not provision a public web server.

## Community and licensing

MDHAPS is free to use under the [MIT license](LICENSE), including commercially. Preserve its copyright and license notice when distributing copies or substantial portions. Dependencies retain their own terms. See [attribution and source repositories](THIRD_PARTY_NOTICES.md).

[Contribute](CONTRIBUTING.md) · [Report a security issue privately](SECURITY.md) · [Translate the manual](docs/en/localization.md)
