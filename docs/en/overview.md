# MDHAPS at a glance

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** combines a FastAPI content API with a Next.js editorial workspace and two themes, Default and Studio. Run a single publication or manage separate client installations.

[Read the manual](README.md) · [Server installation](production.md) · [Release archives](releases.md) · [Third-party notices](../../THIRD_PARTY_NOTICES.md)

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

For an existing site, [back up and rehearse restoration](recovery.md) before updating. Upgrading from MDHAPS `1.0.0` to `1.0.1` moves the database schema from revision `026` to `027`. Upgrading from `1.0.1` to `1.1.0` does not change the schema, which stays at revision `027`. Changes to block styling alone no longer mark translations as outdated. The development launcher does not provision a public web server.

## Community and licensing

MDHAPS is free to use under the [MIT license](../../LICENSE), including commercially. Preserve its copyright and license notice when distributing copies or substantial portions. Dependencies retain their own terms. See [attribution and source repositories](../../THIRD_PARTY_NOTICES.md).

[Contribute](contributing.md) · [Report a security issue privately](security.md) · [Translate the manual](localization.md)
