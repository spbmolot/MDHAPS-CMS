# Third-party notices · Сторонние компоненты

[English guide](docs/en/licensing.md) · [Руководство на русском](docs/ru/licensing.md) · [MDHAPS MIT](LICENSE)

<!-- prettier-ignore-start -->

The linked repositories identify upstream projects. Their authors retain their rights. This index covers locked npm packages including optional platforms, declared Python requirements and Compose services. Before redistributing bundled dependencies, include their actual licenses and notices and check the selected builds.

Ссылки ведут на исходные проекты. Права сохраняются за их авторами. Перечень охватывает npm-пакеты из файла фиксации зависимостей, включая варианты для других платформ, явные требования Python и сервисы Compose. При передаче сборки с зависимостями приложите их тексты лицензий и уведомлений, проверьте условия именно для выбранных сборок.

## Fonts and icons · Шрифты и значки

- [Inter](https://github.com/rsms/inter) · The Inter Project Authors · [Fontsource](https://github.com/fontsource/font-files) · [OFL-1.1](licenses/inter-OFL.txt)
- [Lucide](https://github.com/lucide-icons/lucide) · Lucide Icons and Contributors · [Feather](https://github.com/feathericons/feather) · Cole Bemis · [ISC and MIT](licenses/lucide-react.txt)

## Editor · Редактор

- [Tiptap](https://github.com/ueberdosis/tiptap/blob/4b8d4e9434cdaf624d1c982f3b99f95d1359b4e1/LICENSE.md) · Tiptap GmbH · [MIT](licenses/tiptap.txt)

## Runtime and tools · Среда и инструменты

[CPython](https://github.com/python/cpython) · [Node.js](https://github.com/nodejs/node) · [pnpm](https://github.com/pnpm/pnpm) · [pip](https://github.com/pypa/pip) · [PostgreSQL](https://github.com/postgres/postgres) · [SQLite](https://github.com/sqlite/sqlite) · [nginx](https://github.com/nginx/nginx) · [Docker Compose](https://github.com/docker/compose) · [Certbot](https://github.com/certbot/certbot) · [win-acme](https://github.com/win-acme/win-acme) · [NSSM](https://nssm.cc/) · [Gitleaks](https://github.com/gitleaks/gitleaks)

[Redis licensing by version · Условия Redis по версиям](https://redis.io/legal/licenses/). The Redis server and the Python client have separate licenses. Сервер Redis и клиент Python имеют собственные лицензии.

[Memurai Developer](https://docs.memurai.com/en/config-license) on Windows is only for development and testing. На Windows для Memurai Developer допустимы только разработка и тестирование.

## Compose services · Сервисы Compose

| Source · Исходный код | License · Лицензия | Package · Пакет |
| --- | --- | --- |
| [ClickHouse/ClickHouse](https://github.com/ClickHouse/ClickHouse) | Apache-2.0 | `clickhouse/clickhouse-server@24.8` |
| [meilisearch/meilisearch](https://github.com/meilisearch/meilisearch) | MIT | `getmeili/meilisearch@v1.13.3` |
| [grafana/grafana](https://github.com/grafana/grafana) | AGPL-3.0-only | `grafana/grafana@10.2.2` |
| [jaegertracing/jaeger](https://github.com/jaegertracing/jaeger) | Apache-2.0 | `jaegertracing/all-in-one@1.52` |
| [open-telemetry/opentelemetry-collector-contrib](https://github.com/open-telemetry/opentelemetry-collector-contrib) | Apache-2.0 | `otel/opentelemetry-collector-contrib@0.91.0` |
| [prometheus/prometheus](https://github.com/prometheus/prometheus) | Apache-2.0 | `prom/prometheus@v2.48.0` |
| [redis/redis](https://github.com/redis/redis) | version-specific | `redis@7-alpine` |

## Python requirements · Зависимости Python

| Source · Исходный код | License · Лицензия | Package · Пакет |
| --- | --- | --- |
| [aio-libs/aiohttp](https://github.com/aio-libs/aiohttp) | Apache-2.0 AND MIT | `aiohttp==3.14.5` |
| [omnilib/aiosqlite](https://github.com/omnilib/aiosqlite) | MIT | `aiosqlite==0.19.0` |
| [sqlalchemy/alembic](https://github.com/sqlalchemy/alembic) | MIT | `alembic==1.13.1` |
| [MagicStack/asyncpg](https://github.com/MagicStack/asyncpg) | Apache-2.0 | `asyncpg==0.29.0` |
| [pyca/bcrypt](https://github.com/pyca/bcrypt) | Apache-2.0 | `bcrypt==4.1.2` |
| [ClickHouse/clickhouse-connect](https://github.com/ClickHouse/clickhouse-connect) | Apache-2.0 | `clickhouse-connect==0.7.0` |
| [pyca/cryptography](https://github.com/pyca/cryptography) | Apache-2.0 OR BSD-3-Clause | `cryptography==49.0.0` |
| [rthalley/dnspython](https://github.com/rthalley/dnspython) | ISC | `dnspython==2.8.0` |
| [cunla/fakeredis-py](https://github.com/cunla/fakeredis-py) | BSD-3-Clause | `fakeredis==2.26.1` |
| [fastapi/fastapi](https://github.com/fastapi/fastapi) | MIT | `fastapi==0.109.0` |
| [python-greenlet/greenlet](https://github.com/python-greenlet/greenlet) | MIT AND PSF-2.0 | `greenlet==3.0.3` |
| [benoitc/gunicorn](https://github.com/benoitc/gunicorn) | MIT | `gunicorn==21.2.0` |
| [encode/httpx](https://github.com/encode/httpx) | BSD-3-Clause | `httpx==0.26.0` |
| [meilisearch/meilisearch-python](https://github.com/meilisearch/meilisearch-python) | MIT | `meilisearch==0.31.0` |
| [python/mypy](https://github.com/python/mypy) | MIT | `mypy==1.8.0` |
| [numpy/numpy](https://github.com/numpy/numpy) | BSD-3-Clause + bundled notices | `numpy==2.2.6` |
| [microsoft/onnxruntime](https://github.com/microsoft/onnxruntime) | MIT | `onnxruntime==1.32.0` |
| [open-telemetry/opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python) | Apache-2.0 | `opentelemetry-api==1.29.0`, `opentelemetry-exporter-otlp-proto-http==1.29.0`, `opentelemetry-sdk==1.29.0` |
| [open-telemetry/opentelemetry-python-contrib](https://github.com/open-telemetry/opentelemetry-python-contrib) | Apache-2.0 | `opentelemetry-instrumentation-fastapi==0.50b0`, `opentelemetry-instrumentation-httpx==0.50b0`, `opentelemetry-instrumentation-sqlalchemy==0.50b0` |
| [python-pillow/Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU | `pillow==13.0.0` |
| [protocolbuffers/protobuf](https://github.com/protocolbuffers/protobuf) | BSD-3-Clause | `protobuf>=5.29,<6` |
| [giampaolo/psutil](https://github.com/giampaolo/psutil) | BSD-3-Clause | `psutil==7.2.2` |
| [pydantic/pydantic-settings](https://github.com/pydantic/pydantic-settings) | MIT | `pydantic-settings==2.1.0` |
| [pydantic/pydantic](https://github.com/pydantic/pydantic) | MIT | `pydantic==2.5.3` |
| [jpadilla/pyjwt](https://github.com/jpadilla/pyjwt) | MIT | `pyjwt==2.9.0` |
| [pytest-dev/pytest-asyncio](https://github.com/pytest-dev/pytest-asyncio) | Apache-2.0 | `pytest-asyncio==0.23.3` |
| [pytest-dev/pytest-cov](https://github.com/pytest-dev/pytest-cov) | MIT | `pytest-cov==4.1.0` |
| [pytest-dev/pytest](https://github.com/pytest-dev/pytest) | MIT | `pytest==7.4.4` |
| [theskumar/python-dotenv](https://github.com/theskumar/python-dotenv) | BSD-3-Clause | `python-dotenv==1.0.0` |
| [redis/redis-py](https://github.com/redis/redis-py) | MIT | `redis==5.0.1` |
| [astral-sh/ruff](https://github.com/astral-sh/ruff) | MIT | `ruff==0.1.14` |
| [google/sentencepiece](https://github.com/google/sentencepiece) | Apache-2.0 | `sentencepiece==0.2.3` |
| [sqlalchemy/sqlalchemy](https://github.com/sqlalchemy/sqlalchemy) | MIT | `sqlalchemy==2.0.25` |
| [strawberry-graphql/strawberry](https://github.com/strawberry-graphql/strawberry) | MIT | `strawberry-graphql==0.341.3` |
| [hynek/structlog](https://github.com/hynek/structlog) | MIT OR Apache-2.0 | `structlog==24.1.0` |
| [huggingface/tokenizers](https://github.com/huggingface/tokenizers) | Apache-2.0 | `tokenizers==0.21.4` |
| [Kludex/uvicorn](https://github.com/Kludex/uvicorn) | BSD-3-Clause | `uvicorn==0.41.0` |

## Direct npm package names · Прямые зависимости npm

| Source · Исходный код | License · Лицензия | Package · Пакет |
| --- | --- | --- |
| [changesets/changesets](https://github.com/changesets/changesets) | MIT | `@changesets/cli@2.29.7` |
| [conventional-changelog/commitlint](https://github.com/conventional-changelog/commitlint) | MIT | `@commitlint/cli@18.6.1`, `@commitlint/config-conventional@18.6.3` |
| [fontsource/font-files](https://github.com/fontsource/font-files) | OFL-1.1 | `@fontsource-variable/inter@5.3.2` |
| [SBoudrias/Inquirer.js](https://github.com/SBoudrias/Inquirer.js) | MIT | `@inquirer/prompts@3.3.2` |
| [modelcontextprotocol/typescript-sdk](https://github.com/modelcontextprotocol/typescript-sdk) | MIT | `@modelcontextprotocol/sdk@1.23.1` |
| [vercel/next.js](https://github.com/vercel/next.js) | MIT | `@next/eslint-plugin-next@16.5.3`, `next@16.5.3` |
| [microsoft/playwright](https://github.com/microsoft/playwright) | Apache-2.0 | `@playwright/test@1.61.0` |
| [tailwindlabs/tailwindcss-typography](https://github.com/tailwindlabs/tailwindcss-typography) | MIT | `@tailwindcss/typography@0.5.19` |
| [ueberdosis/tiptap](https://github.com/ueberdosis/tiptap) | MIT | `@tiptap/core@2.27.2`, `@tiptap/extension-image@2.27.2`, `@tiptap/extension-link@2.27.2`, `@tiptap/extension-placeholder@2.27.2`, `@tiptap/extension-text-align@2.27.2`, `@tiptap/extension-underline@2.27.2`, `@tiptap/pm@2.27.2`, `@tiptap/react@2.27.2`, `@tiptap/starter-kit@2.27.2` |
| [DefinitelyTyped/DefinitelyTyped](https://github.com/DefinitelyTyped/DefinitelyTyped) | MIT | `@types/fs-extra@11.0.4`, `@types/node@12.20.55`, `@types/node@20.19.24`, `@types/react@19.3.4`, `@types/react-dom@19.3.0`, `@types/sanitize-html@2.16.1` |
| [typescript-eslint/typescript-eslint](https://github.com/typescript-eslint/typescript-eslint) | MIT | `@typescript-eslint/eslint-plugin@6.21.0` |
| [typescript-eslint/typescript-eslint](https://github.com/typescript-eslint/typescript-eslint) | BSD-2-Clause | `@typescript-eslint/parser@6.21.0` |
| [postcss/autoprefixer](https://github.com/postcss/autoprefixer) | MIT | `autoprefixer@10.4.21` |
| [chalk/chalk](https://github.com/chalk/chalk) | MIT | `chalk@4.1.2`, `chalk@5.6.2` |
| [prettier/eslint-config-prettier](https://github.com/prettier/eslint-config-prettier) | MIT | `eslint-config-prettier@9.1.2` |
| [import-js/eslint-plugin-import](https://github.com/import-js/eslint-plugin-import) | MIT | `eslint-plugin-import@2.32.0` |
| [jsx-eslint/eslint-plugin-jsx-a11y](https://github.com/jsx-eslint/eslint-plugin-jsx-a11y) | MIT | `eslint-plugin-jsx-a11y@6.10.2` |
| [facebook/react](https://github.com/facebook/react) | MIT | `eslint-plugin-react-hooks@5.2.0`, `server-only@0.0.1` |
| [jsx-eslint/eslint-plugin-react](https://github.com/jsx-eslint/eslint-plugin-react) | MIT | `eslint-plugin-react@7.37.5` |
| [eslint/eslint](https://github.com/eslint/eslint) | MIT | `eslint@8.57.1` |
| [jprichardson/node-fs-extra](https://github.com/jprichardson/node-fs-extra) | MIT | `fs-extra@11.3.2`, `fs-extra@7.0.1`, `fs-extra@8.1.0` |
| [typicode/husky](https://github.com/typicode/husky) | MIT | `husky@9.1.7` |
| [luin/ioredis](https://github.com/luin/ioredis) | MIT | `ioredis@5.8.2` |
| [sindresorhus/ky](https://github.com/sindresorhus/ky) | MIT | `ky@1.13.0` |
| [lint-staged/lint-staged](https://github.com/lint-staged/lint-staged) | MIT | `lint-staged@15.5.2` |
| [lucide-icons/lucide](https://github.com/lucide-icons/lucide) | ISC AND MIT | `lucide-react@1.77.0` |
| [markdown-it/markdown-it](https://github.com/markdown-it/markdown-it) | MIT | `markdown-it@14.1.0` |
| [postcss/postcss](https://github.com/postcss/postcss) | MIT | `postcss@8.5.15`, `postcss@8.5.23`, `postcss@8.5.6` |
| [prettier/prettier](https://github.com/prettier/prettier) | MIT | `prettier@2.8.8`, `prettier@3.6.2` |
| [react/react](https://github.com/react/react) | MIT | `react@19.3.1`, `react-dom@19.3.1` |
| [apostrophecms/apostrophe](https://github.com/apostrophecms/apostrophe) | MIT | `sanitize-html@2.17.7` |
| [tailwindlabs/tailwindcss](https://github.com/tailwindlabs/tailwindcss) | MIT | `tailwindcss@3.4.18` |
| [egoist/tsup](https://github.com/egoist/tsup) | MIT | `tsup@8.5.0` |
| [vercel/turbo](https://github.com/vercel/turbo) | MPL-2.0 | `turbo@1.13.4` |
| [microsoft/TypeScript](https://github.com/microsoft/TypeScript) | Apache-2.0 | `typescript@5.9.3` |
| [vitest-dev/vitest](https://github.com/vitest-dev/vitest) | MIT | `vitest@1.6.1` |
| [colinhacks/zod](https://github.com/colinhacks/zod) | MIT | `zod@3.25.76` |

## Other locked npm packages · Остальные зависимости npm

| Source · Исходный код | License · Лицензия | Package · Пакет |
| --- | --- | --- |
| [sindresorhus/quick-lru](https://github.com/sindresorhus/quick-lru) | MIT | `@alloc/quick-lru@5.2.0`, `quick-lru@4.0.1` |
| [babel/babel](https://github.com/babel/babel) | MIT | `@babel/code-frame@7.27.1`, `@babel/helper-validator-identifier@7.28.5`, `@babel/runtime@7.28.4` |
| [changesets/changesets](https://github.com/changesets/changesets) | MIT | `@changesets/apply-release-plan@7.0.13`, `@changesets/assemble-release-plan@6.0.9`, `@changesets/changelog-git@0.2.1`, `@changesets/config@3.1.1`, `@changesets/errors@0.2.0`, `@changesets/get-dependents-graph@2.1.3`, `@changesets/get-release-plan@4.0.13`, `@changesets/get-version-range-type@0.4.0`, `@changesets/git@3.0.4`, `@changesets/logger@0.1.1`, `@changesets/parse@0.4.1`, `@changesets/pre@2.0.2`, `@changesets/read@0.6.5`, `@changesets/should-skip-package@0.1.2`, `@changesets/types@4.1.0`, `@changesets/types@6.1.0`, `@changesets/write@0.4.0` |
| [conventional-changelog/commitlint](https://github.com/conventional-changelog/commitlint) | MIT | `@commitlint/config-validator@18.6.1`, `@commitlint/ensure@18.6.1`, `@commitlint/execute-rule@18.6.1`, `@commitlint/format@18.6.1`, `@commitlint/is-ignored@18.6.1`, `@commitlint/lint@18.6.1`, `@commitlint/load@18.6.1`, `@commitlint/message@18.6.1`, `@commitlint/parse@18.6.1`, `@commitlint/read@18.6.1`, `@commitlint/resolve-extends@18.6.1`, `@commitlint/rules@18.6.1`, `@commitlint/to-lines@18.6.1`, `@commitlint/top-level@18.6.1`, `@commitlint/types@18.6.1` |
| [toyobayashi/emnapi](https://github.com/toyobayashi/emnapi) | MIT | `@emnapi/runtime@1.11.3` |
| [evanw/esbuild](https://github.com/evanw/esbuild) | MIT | `@esbuild/aix-ppc64@0.21.5`, `@esbuild/aix-ppc64@0.25.12`, `@esbuild/android-arm@0.21.5`, `@esbuild/android-arm@0.25.12`, `@esbuild/android-arm64@0.21.5`, `@esbuild/android-arm64@0.25.12`, `@esbuild/android-x64@0.21.5`, `@esbuild/android-x64@0.25.12`, `@esbuild/darwin-arm64@0.21.5`, `@esbuild/darwin-arm64@0.25.12`, `@esbuild/darwin-x64@0.21.5`, `@esbuild/darwin-x64@0.25.12`, `@esbuild/freebsd-arm64@0.21.5`, `@esbuild/freebsd-arm64@0.25.12`, `@esbuild/freebsd-x64@0.21.5`, `@esbuild/freebsd-x64@0.25.12`, `@esbuild/linux-arm@0.21.5`, `@esbuild/linux-arm@0.25.12`, `@esbuild/linux-arm64@0.21.5`, `@esbuild/linux-arm64@0.25.12`, `@esbuild/linux-ia32@0.21.5`, `@esbuild/linux-ia32@0.25.12`, `@esbuild/linux-loong64@0.21.5`, `@esbuild/linux-loong64@0.25.12`, `@esbuild/linux-mips64el@0.21.5`, `@esbuild/linux-mips64el@0.25.12`, `@esbuild/linux-ppc64@0.21.5`, `@esbuild/linux-ppc64@0.25.12`, `@esbuild/linux-riscv64@0.21.5`, `@esbuild/linux-riscv64@0.25.12`, `@esbuild/linux-s390x@0.21.5`, `@esbuild/linux-s390x@0.25.12`, `@esbuild/linux-x64@0.21.5`, `@esbuild/linux-x64@0.25.12`, `@esbuild/netbsd-arm64@0.25.12`, `@esbuild/netbsd-x64@0.21.5`, `@esbuild/netbsd-x64@0.25.12`, `@esbuild/openbsd-arm64@0.25.12`, `@esbuild/openbsd-x64@0.21.5`, `@esbuild/openbsd-x64@0.25.12`, `@esbuild/openharmony-arm64@0.25.12`, `@esbuild/sunos-x64@0.21.5`, `@esbuild/sunos-x64@0.25.12`, `@esbuild/win32-arm64@0.21.5`, `@esbuild/win32-arm64@0.25.12`, `@esbuild/win32-ia32@0.21.5`, `@esbuild/win32-ia32@0.25.12`, `@esbuild/win32-x64@0.21.5`, `@esbuild/win32-x64@0.25.12`, `esbuild@0.21.5`, `esbuild@0.25.12` |
| [eslint-community/eslint-utils](https://github.com/eslint-community/eslint-utils) | MIT | `@eslint-community/eslint-utils@4.9.0`, `@eslint-community/eslint-utils@4.9.1` |
| [eslint-community/regexpp](https://github.com/eslint-community/regexpp) | MIT | `@eslint-community/regexpp@4.12.2` |
| [eslint/eslintrc](https://github.com/eslint/eslintrc) | MIT | `@eslint/eslintrc@2.1.4` |
| [eslint/eslint](https://github.com/eslint/eslint) | MIT | `@eslint/js@8.57.1` |
| [humanwhocodes/config-array](https://github.com/humanwhocodes/config-array) | Apache-2.0 | `@humanwhocodes/config-array@0.13.0` |
| [humanwhocodes/module-importer](https://github.com/humanwhocodes/module-importer) | Apache-2.0 | `@humanwhocodes/module-importer@1.0.1` |
| [humanwhocodes/object-schema](https://github.com/humanwhocodes/object-schema) | BSD-3-Clause | `@humanwhocodes/object-schema@2.0.3` |
| [lovell/colour](https://github.com/lovell/colour) | MIT | `@img/colour@1.1.0` |
| [lovell/sharp](https://github.com/lovell/sharp) | Apache-2.0 | `@img/sharp-darwin-arm64@0.35.6`, `@img/sharp-darwin-x64@0.35.6`, `@img/sharp-freebsd-wasm32@0.35.6`, `@img/sharp-linux-arm@0.35.6`, `@img/sharp-linux-arm64@0.35.6`, `@img/sharp-linux-ppc64@0.35.6`, `@img/sharp-linux-riscv64@0.35.6`, `@img/sharp-linux-s390x@0.35.6`, `@img/sharp-linux-x64@0.35.6`, `@img/sharp-linuxmusl-arm64@0.35.6`, `@img/sharp-linuxmusl-x64@0.35.6`, `@img/sharp-webcontainers-wasm32@0.35.6`, `sharp@0.35.6` |
| [lovell/sharp-libvips](https://github.com/lovell/sharp-libvips) | LGPL-3.0-or-later | `@img/sharp-libvips-darwin-arm64@1.3.5`, `@img/sharp-libvips-darwin-x64@1.3.5`, `@img/sharp-libvips-linux-arm@1.3.5`, `@img/sharp-libvips-linux-arm64@1.3.5`, `@img/sharp-libvips-linux-ppc64@1.3.5`, `@img/sharp-libvips-linux-riscv64@1.3.5`, `@img/sharp-libvips-linux-s390x@1.3.5`, `@img/sharp-libvips-linux-x64@1.3.5`, `@img/sharp-libvips-linuxmusl-arm64@1.3.5`, `@img/sharp-libvips-linuxmusl-x64@1.3.5` |
| [lovell/sharp](https://github.com/lovell/sharp) | Apache-2.0 AND LGPL-3.0-or-later AND MIT | `@img/sharp-wasm32@0.35.6` |
| [lovell/sharp](https://github.com/lovell/sharp) | Apache-2.0 AND LGPL-3.0-or-later | `@img/sharp-win32-arm64@0.35.6`, `@img/sharp-win32-ia32@0.35.6`, `@img/sharp-win32-x64@0.35.6` |
| [SBoudrias/Inquirer.js](https://github.com/SBoudrias/Inquirer.js) | MIT | `@inquirer/checkbox@1.5.2`, `@inquirer/confirm@2.0.17`, `@inquirer/core@6.0.0`, `@inquirer/editor@1.2.15`, `@inquirer/expand@1.1.16`, `@inquirer/external-editor@1.0.2`, `@inquirer/input@1.2.16`, `@inquirer/password@1.1.16`, `@inquirer/rawlist@1.2.16`, `@inquirer/select@1.3.3`, `@inquirer/type@1.5.5` |
| [ioredis/commands](https://github.com/ioredis/commands) | MIT | `@ioredis/commands@1.4.0` |
| [yargs/cliui](https://github.com/yargs/cliui) | ISC | `@isaacs/cliui@8.0.2`, `cliui@8.0.1` |
| [jestjs/jest](https://github.com/jestjs/jest) | MIT | `@jest/schemas@29.6.3`, `diff-sequences@29.6.3`, `pretty-format@29.7.0` |
| [jridgewell/sourcemaps](https://github.com/jridgewell/sourcemaps) | MIT | `@jridgewell/gen-mapping@0.3.13`, `@jridgewell/sourcemap-codec@1.5.5`, `@jridgewell/trace-mapping@0.3.31` |
| [jridgewell/resolve-uri](https://github.com/jridgewell/resolve-uri) | MIT | `@jridgewell/resolve-uri@3.1.2` |
| [Thinkmill/manypkg](https://github.com/Thinkmill/manypkg) | MIT | `@manypkg/find-root@1.1.0`, `@manypkg/get-packages@1.1.3` |
| [vercel/next.js](https://github.com/vercel/next.js) | MIT | `@next/env@16.5.3`, `@next/swc-darwin-arm64@16.5.3`, `@next/swc-darwin-x64@16.5.3`, `@next/swc-linux-arm64-gnu@16.5.3`, `@next/swc-linux-arm64-musl@16.5.3`, `@next/swc-linux-x64-gnu@16.5.3`, `@next/swc-linux-x64-musl@16.5.3`, `@next/swc-win32-arm64-msvc@16.5.3`, `@next/swc-win32-x64-msvc@16.5.3` |
| [vercel-labs/next-safe-image-optimization](https://github.com/vercel-labs/next-safe-image-optimization) | MIT | `@next/safe-image-optimization@0.0.5`, `@next/safe-image-optimization-darwin-arm64@0.0.5`, `@next/safe-image-optimization-darwin-x64@0.0.5`, `@next/safe-image-optimization-freebsd-wasm@0.0.5`, `@next/safe-image-optimization-linux-arm64-gnu@0.0.5`, `@next/safe-image-optimization-linux-arm64-musl@0.0.5`, `@next/safe-image-optimization-linux-riscv64-gnu@0.0.5`, `@next/safe-image-optimization-linux-x64-gnu@0.0.5`, `@next/safe-image-optimization-linux-x64-musl@0.0.5`, `@next/safe-image-optimization-webcontainers-wasm@0.0.5`, `@next/safe-image-optimization-win32-arm64-msvc@0.0.5`, `@next/safe-image-optimization-win32-x64-msvc@0.0.5` |
| [nodelib/nodelib](https://github.com/nodelib/nodelib) | MIT | `@nodelib/fs.scandir@2.1.5`, `@nodelib/fs.stat@2.0.5`, `@nodelib/fs.walk@1.2.8` |
| [pkgjs/parseargs](https://github.com/pkgjs/parseargs) | MIT | `@pkgjs/parseargs@0.11.0` |
| [popperjs/popper-core](https://github.com/popperjs/popper-core) | MIT | `@popperjs/core@2.11.8` |
| [remirror/remirror](https://github.com/remirror/remirror) | MIT | `@remirror/core-constants@3.0.0`, `prosemirror-trailing-node@3.0.0` |
| [rollup/rollup](https://github.com/rollup/rollup) | MIT | `@rollup/rollup-android-arm-eabi@4.52.5`, `@rollup/rollup-android-arm64@4.52.5`, `@rollup/rollup-darwin-arm64@4.52.5`, `@rollup/rollup-darwin-x64@4.52.5`, `@rollup/rollup-freebsd-arm64@4.52.5`, `@rollup/rollup-freebsd-x64@4.52.5`, `@rollup/rollup-linux-arm-gnueabihf@4.52.5`, `@rollup/rollup-linux-arm-musleabihf@4.52.5`, `@rollup/rollup-linux-arm64-gnu@4.52.5`, `@rollup/rollup-linux-arm64-musl@4.52.5`, `@rollup/rollup-linux-loong64-gnu@4.52.5`, `@rollup/rollup-linux-ppc64-gnu@4.52.5`, `@rollup/rollup-linux-riscv64-gnu@4.52.5`, `@rollup/rollup-linux-riscv64-musl@4.52.5`, `@rollup/rollup-linux-s390x-gnu@4.52.5`, `@rollup/rollup-linux-x64-gnu@4.52.5`, `@rollup/rollup-linux-x64-musl@4.52.5`, `@rollup/rollup-openharmony-arm64@4.52.5`, `@rollup/rollup-win32-arm64-msvc@4.52.5`, `@rollup/rollup-win32-ia32-msvc@4.52.5`, `@rollup/rollup-win32-x64-gnu@4.52.5`, `@rollup/rollup-win32-x64-msvc@4.52.5`, `rollup@4.52.5` |
| [rtsao/scc](https://github.com/rtsao/scc) | MIT | `@rtsao/scc@1.1.0` |
| [sinclairzx81/typebox](https://github.com/sinclairzx81/typebox) | MIT | `@sinclair/typebox@0.27.8` |
| [swc-project/swc](https://github.com/swc-project/swc) | Apache-2.0 | `@swc/helpers@0.5.24` |
| [ueberdosis/tiptap](https://github.com/ueberdosis/tiptap) | MIT | `@tiptap/extension-blockquote@2.27.2`, `@tiptap/extension-bold@2.27.2`, `@tiptap/extension-bubble-menu@2.27.2`, `@tiptap/extension-bullet-list@2.27.2`, `@tiptap/extension-code@2.27.2`, `@tiptap/extension-code-block@2.27.2`, `@tiptap/extension-document@2.27.2`, `@tiptap/extension-dropcursor@2.27.2`, `@tiptap/extension-floating-menu@2.27.2`, `@tiptap/extension-gapcursor@2.27.2`, `@tiptap/extension-hard-break@2.27.2`, `@tiptap/extension-heading@2.27.2`, `@tiptap/extension-history@2.27.2`, `@tiptap/extension-horizontal-rule@2.27.2`, `@tiptap/extension-italic@2.27.2`, `@tiptap/extension-list-item@2.27.2`, `@tiptap/extension-ordered-list@2.27.2`, `@tiptap/extension-paragraph@2.27.2`, `@tiptap/extension-strike@2.27.2`, `@tiptap/extension-text@2.27.2`, `@tiptap/extension-text-style@2.27.2` |
| [DefinitelyTyped/DefinitelyTyped](https://github.com/DefinitelyTyped/DefinitelyTyped) | MIT | `@types/estree@1.0.8`, `@types/json-schema@7.0.15`, `@types/json5@0.0.29`, `@types/jsonfile@6.1.4`, `@types/linkify-it@5.0.0`, `@types/markdown-it@14.1.2`, `@types/mdurl@2.0.0`, `@types/minimist@1.2.5`, `@types/mute-stream@0.0.4`, `@types/normalize-package-data@2.4.4`, `@types/semver@7.7.1`, `@types/use-sync-external-store@0.0.6`, `@types/wrap-ansi@3.0.0` |
| [typescript-eslint/typescript-eslint](https://github.com/typescript-eslint/typescript-eslint) | MIT | `@typescript-eslint/scope-manager@6.21.0`, `@typescript-eslint/type-utils@6.21.0`, `@typescript-eslint/types@6.21.0`, `@typescript-eslint/utils@6.21.0`, `@typescript-eslint/visitor-keys@6.21.0` |
| [typescript-eslint/typescript-eslint](https://github.com/typescript-eslint/typescript-eslint) | BSD-2-Clause | `@typescript-eslint/typescript-estree@6.21.0` |
| [ungap/structured-clone](https://github.com/ungap/structured-clone) | ISC | `@ungap/structured-clone@1.3.0` |
| [vitest-dev/vitest](https://github.com/vitest-dev/vitest) | MIT | `@vitest/expect@1.6.1`, `@vitest/runner@1.6.1`, `@vitest/snapshot@1.6.1`, `@vitest/spy@1.6.1`, `@vitest/utils@1.6.1`, `vite-node@1.6.1` |
| [jshttp/accepts](https://github.com/jshttp/accepts) | MIT | `accepts@2.0.0` |
| [acornjs/acorn-jsx](https://github.com/acornjs/acorn-jsx) | MIT | `acorn-jsx@5.3.2` |
| [acornjs/acorn](https://github.com/acornjs/acorn) | MIT | `acorn@8.15.0`, `acorn-walk@8.3.4` |
| [ajv-validator/ajv-formats](https://github.com/ajv-validator/ajv-formats) | MIT | `ajv-formats@3.0.1` |
| [ajv-validator/ajv](https://github.com/ajv-validator/ajv) | MIT | `ajv@6.12.6`, `ajv@8.17.1` |
| [doowb/ansi-colors](https://github.com/doowb/ansi-colors) | MIT | `ansi-colors@4.1.3` |
| [sindresorhus/ansi-escapes](https://github.com/sindresorhus/ansi-escapes) | MIT | `ansi-escapes@4.3.2`, `ansi-escapes@7.1.1` |
| [chalk/ansi-regex](https://github.com/chalk/ansi-regex) | MIT | `ansi-regex@5.0.1`, `ansi-regex@6.2.2` |
| [chalk/ansi-styles](https://github.com/chalk/ansi-styles) | MIT | `ansi-styles@4.3.0`, `ansi-styles@5.2.0`, `ansi-styles@6.2.3` |
| [kevinbeaty/any-promise](https://github.com/kevinbeaty/any-promise) | MIT | `any-promise@1.3.0` |
| [micromatch/anymatch](https://github.com/micromatch/anymatch) | ISC | `anymatch@3.1.3` |
| [vercel/arg](https://github.com/vercel/arg) | MIT | `arg@5.0.2` |
| [nodeca/argparse](https://github.com/nodeca/argparse) | MIT | `argparse@1.0.10` |
| [nodeca/argparse](https://github.com/nodeca/argparse) | Python-2.0 | `argparse@2.0.1` |
| [A11yance/aria-query](https://github.com/A11yance/aria-query) | Apache-2.0 | `aria-query@5.3.2` |
| [inspect-js/array-buffer-byte-length](https://github.com/inspect-js/array-buffer-byte-length) | MIT | `array-buffer-byte-length@1.0.2` |
| [stevemao/array-ify](https://github.com/stevemao/array-ify) | MIT | `array-ify@1.0.0` |
| [es-shims/array-includes](https://github.com/es-shims/array-includes) | MIT | `array-includes@3.1.9` |
| [sindresorhus/array-union](https://github.com/sindresorhus/array-union) | MIT | `array-union@2.1.0` |
| [es-shims/Array.prototype.findLast](https://github.com/es-shims/Array.prototype.findLast) | MIT | `array.prototype.findlast@1.2.5` |
| [es-shims/Array.prototype.findLastIndex](https://github.com/es-shims/Array.prototype.findLastIndex) | MIT | `array.prototype.findlastindex@1.2.6` |
| [es-shims/Array.prototype.flat](https://github.com/es-shims/Array.prototype.flat) | MIT | `array.prototype.flat@1.3.3` |
| [es-shims/Array.prototype.flatMap](https://github.com/es-shims/Array.prototype.flatMap) | MIT | `array.prototype.flatmap@1.3.3` |
| [es-shims/Array.prototype.toSorted](https://github.com/es-shims/Array.prototype.toSorted) | MIT | `array.prototype.tosorted@1.1.4` |
| [es-shims/ArrayBuffer.prototype.slice](https://github.com/es-shims/ArrayBuffer.prototype.slice) | MIT | `arraybuffer.prototype.slice@1.0.4` |
| [sindresorhus/arrify](https://github.com/sindresorhus/arrify) | MIT | `arrify@1.0.1` |
| [chaijs/assertion-error](https://github.com/chaijs/assertion-error) | MIT | `assertion-error@1.1.0` |
| [kyldvs/ast-types-flow](https://github.com/kyldvs/ast-types-flow) | MIT | `ast-types-flow@0.0.8` |
| [ljharb/async-function](https://github.com/ljharb/async-function) | MIT | `async-function@1.0.0` |
| [inspect-js/available-typed-arrays](https://github.com/inspect-js/available-typed-arrays) | MIT | `available-typed-arrays@1.0.7` |
| [dequelabs/axe-core](https://github.com/dequelabs/axe-core) | MPL-2.0 | `axe-core@4.11.0` |
| [A11yance/axobject-query](https://github.com/A11yance/axobject-query) | Apache-2.0 | `axobject-query@4.1.0` |
| [juliangruber/balanced-match](https://github.com/juliangruber/balanced-match) | MIT | `balanced-match@1.0.2` |
| [web-platform-dx/baseline-browser-mapping](https://github.com/web-platform-dx/baseline-browser-mapping) | Apache-2.0 | `baseline-browser-mapping@2.11.46`, `baseline-browser-mapping@2.8.23` |
| [zkochan/packages](https://github.com/zkochan/packages) | MIT | `better-path-resolve@1.0.0`, `is-subdir@1.2.0`, `read-yaml-file@1.1.0` |
| [sindresorhus/binary-extensions](https://github.com/sindresorhus/binary-extensions) | MIT | `binary-extensions@2.3.0` |
| [expressjs/body-parser](https://github.com/expressjs/body-parser) | MIT | `body-parser@2.4.0` |
| [juliangruber/brace-expansion](https://github.com/juliangruber/brace-expansion) | MIT | `brace-expansion@1.1.12`, `brace-expansion@2.0.2` |
| [micromatch/braces](https://github.com/micromatch/braces) | MIT | `braces@3.0.3` |
| [browserslist/browserslist](https://github.com/browserslist/browserslist) | MIT | `browserslist@4.27.0` |
| [egoist/bundle-require](https://github.com/egoist/bundle-require) | MIT | `bundle-require@5.1.0` |
| [visionmedia/bytes.js](https://github.com/visionmedia/bytes.js) | MIT | `bytes@3.1.2` |
| [egoist/cac](https://github.com/egoist/cac) | MIT | `cac@6.7.14` |
| [ljharb/call-bind-apply-helpers](https://github.com/ljharb/call-bind-apply-helpers) | MIT | `call-bind-apply-helpers@1.0.2` |
| [ljharb/call-bind](https://github.com/ljharb/call-bind) | MIT | `call-bind@1.0.8` |
| [ljharb/call-bound](https://github.com/ljharb/call-bound) | MIT | `call-bound@1.0.4` |
| [sindresorhus/callsites](https://github.com/sindresorhus/callsites) | MIT | `callsites@3.1.0` |
| [stevenvachon/camelcase-css](https://github.com/stevenvachon/camelcase-css) | MIT | `camelcase-css@2.0.1` |
| [sindresorhus/camelcase-keys](https://github.com/sindresorhus/camelcase-keys) | MIT | `camelcase-keys@6.2.2` |
| [sindresorhus/camelcase](https://github.com/sindresorhus/camelcase) | MIT | `camelcase@5.3.1` |
| [browserslist/caniuse-lite](https://github.com/browserslist/caniuse-lite) | CC-BY-4.0 | `caniuse-lite@1.0.30001753`, `caniuse-lite@1.0.30001799` |
| [chaijs/chai](https://github.com/chaijs/chai) | MIT | `chai@4.5.0` |
| [runk/node-chardet](https://github.com/runk/node-chardet) | MIT | `chardet@0.7.0`, `chardet@2.1.1` |
| [chaijs/check-error](https://github.com/chaijs/check-error) | MIT | `check-error@1.0.3` |
| [paulmillr/chokidar](https://github.com/paulmillr/chokidar) | MIT | `chokidar@3.6.0`, `chokidar@4.0.3` |
| [watson/ci-info](https://github.com/watson/ci-info) | MIT | `ci-info@3.9.0` |
| [sindresorhus/cli-cursor](https://github.com/sindresorhus/cli-cursor) | MIT | `cli-cursor@5.0.0` |
| [sindresorhus/cli-spinners](https://github.com/sindresorhus/cli-spinners) | MIT | `cli-spinners@2.9.2` |
| [sindresorhus/cli-truncate](https://github.com/sindresorhus/cli-truncate) | MIT | `cli-truncate@4.0.0` |
| [knownasilya/cli-width](https://github.com/knownasilya/cli-width) | ISC | `cli-width@4.1.0` |
| [facebook/react](https://github.com/facebook/react) | MIT | `client-only@0.0.1`, `react-is@16.13.1`, `react-is@18.3.1`, `use-sync-external-store@1.6.0` |
| [Salakar/cluster-key-slot](https://github.com/Salakar/cluster-key-slot) | Apache-2.0 | `cluster-key-slot@1.1.2` |
| [Qix-/color-convert](https://github.com/Qix-/color-convert) | MIT | `color-convert@2.0.1` |
| [colorjs/color-name](https://github.com/colorjs/color-name) | MIT | `color-name@1.1.4` |
| [jorgebucaran/colorette](https://github.com/jorgebucaran/colorette) | MIT | `colorette@2.0.20` |
| [tj/commander.js](https://github.com/tj/commander.js) | MIT | `commander@13.1.0`, `commander@4.1.1` |
| [stevemao/compare-func](https://github.com/stevemao/compare-func) | MIT | `compare-func@2.0.0` |
| [substack/node-concat-map](https://github.com/substack/node-concat-map) | MIT | `concat-map@0.0.1` |
| [unjs/confbox](https://github.com/unjs/confbox) | MIT | `confbox@0.1.8` |
| [unjs/consola](https://github.com/unjs/consola) | MIT | `consola@3.4.2` |
| [jshttp/content-disposition](https://github.com/jshttp/content-disposition) | MIT | `content-disposition@2.0.1` |
| [jshttp/content-type](https://github.com/jshttp/content-type) | MIT | `content-type@1.0.5`, `content-type@2.1.0` |
| [conventional-changelog/conventional-changelog](https://github.com/conventional-changelog/conventional-changelog) | ISC | `conventional-changelog-angular@7.0.0`, `conventional-changelog-conventionalcommits@7.0.2` |
| [conventional-changelog/conventional-changelog](https://github.com/conventional-changelog/conventional-changelog) | MIT | `conventional-commits-parser@5.0.0`, `git-raw-commits@2.0.11` |
| [visionmedia/node-cookie-signature](https://github.com/visionmedia/node-cookie-signature) | MIT | `cookie-signature@1.2.2` |
| [jshttp/cookie](https://github.com/jshttp/cookie) | MIT | `cookie@0.7.2` |
| [expressjs/cors](https://github.com/expressjs/cors) | MIT | `cors@2.8.6` |
| [Codex-/cosmiconfig-typescript-loader](https://github.com/Codex-/cosmiconfig-typescript-loader) | MIT | `cosmiconfig-typescript-loader@5.1.0` |
| [cosmiconfig/cosmiconfig](https://github.com/cosmiconfig/cosmiconfig) | MIT | `cosmiconfig@8.3.6` |
| [marijnh/crelt](https://github.com/marijnh/crelt) | MIT | `crelt@1.0.6` |
| [moxystudio/node-cross-spawn](https://github.com/moxystudio/node-cross-spawn) | MIT | `cross-spawn@7.0.6` |
| [mathiasbynens/cssesc](https://github.com/mathiasbynens/cssesc) | MIT | `cssesc@3.0.0` |
| [frenic/csstype](https://github.com/frenic/csstype) | MIT | `csstype@3.2.4` |
| [tad-lispy/node-damerau-levenshtein](https://github.com/tad-lispy/node-damerau-levenshtein) | BSD-2-Clause | `damerau-levenshtein@1.0.8` |
| [sindresorhus/dargs](https://github.com/sindresorhus/dargs) | MIT | `dargs@7.0.0` |
| [inspect-js/data-view-buffer](https://github.com/inspect-js/data-view-buffer) | MIT | `data-view-buffer@1.0.2` |
| [inspect-js/data-view-byte-length](https://github.com/inspect-js/data-view-byte-length) | MIT | `data-view-byte-length@1.0.2` |
| [inspect-js/data-view-byte-offset](https://github.com/inspect-js/data-view-byte-offset) | MIT | `data-view-byte-offset@1.0.1` |
| [iamkun/dayjs](https://github.com/iamkun/dayjs) | MIT | `dayjs@1.11.23` |
| [visionmedia/debug](https://github.com/visionmedia/debug) | MIT | `debug@3.2.7` |
| [debug-js/debug](https://github.com/debug-js/debug) | MIT | `debug@4.4.3` |
| [sindresorhus/decamelize-keys](https://github.com/sindresorhus/decamelize-keys) | MIT | `decamelize-keys@1.1.1` |
| [sindresorhus/decamelize](https://github.com/sindresorhus/decamelize) | MIT | `decamelize@1.2.0` |
| [chaijs/deep-eql](https://github.com/chaijs/deep-eql) | MIT | `deep-eql@4.1.4` |
| [thlorenz/deep-is](https://github.com/thlorenz/deep-is) | MIT | `deep-is@0.1.4` |
| [TehShrike/deepmerge](https://github.com/TehShrike/deepmerge) | MIT | `deepmerge@4.3.1` |
| [ljharb/define-data-property](https://github.com/ljharb/define-data-property) | MIT | `define-data-property@1.1.4` |
| [ljharb/define-properties](https://github.com/ljharb/define-properties) | MIT | `define-properties@1.2.1` |
| [invertase/denque](https://github.com/invertase/denque) | Apache-2.0 | `denque@2.1.0` |
| [dougwilson/nodejs-depd](https://github.com/dougwilson/nodejs-depd) | MIT | `depd@2.0.0` |
| [sindresorhus/detect-indent](https://github.com/sindresorhus/detect-indent) | MIT | `detect-indent@6.1.0` |
| [lovell/detect-libc](https://github.com/lovell/detect-libc) | Apache-2.0 | `detect-libc@2.1.2` |
| [dcporter/didyoumean.js](https://github.com/dcporter/didyoumean.js) | Apache-2.0 | `didyoumean@1.2.2` |
| [kevva/dir-glob](https://github.com/kevva/dir-glob) | MIT | `dir-glob@3.0.1` |
| [developit/dlv](https://github.com/developit/dlv) | MIT | `dlv@1.1.3` |
| [eslint/doctrine](https://github.com/eslint/doctrine) | Apache-2.0 | `doctrine@2.1.0`, `doctrine@3.0.0` |
| [cheeriojs/dom-serializer](https://github.com/cheeriojs/dom-serializer) | MIT | `dom-serializer@2.0.0`, `dom-serializer@3.1.1` |
| [fb55/domelementtype](https://github.com/fb55/domelementtype) | BSD-2-Clause | `domelementtype@2.3.0`, `domelementtype@3.0.0` |
| [fb55/domhandler](https://github.com/fb55/domhandler) | BSD-2-Clause | `domhandler@5.0.3`, `domhandler@6.0.1` |
| [fb55/domutils](https://github.com/fb55/domutils) | BSD-2-Clause | `domutils@3.2.2`, `domutils@4.0.2` |
| [sindresorhus/dot-prop](https://github.com/sindresorhus/dot-prop) | MIT | `dot-prop@5.3.0` |
| [es-shims/dunder-proto](https://github.com/es-shims/dunder-proto) | MIT | `dunder-proto@1.0.1` |
| [komagata/eastasianwidth](https://github.com/komagata/eastasianwidth) | MIT | `eastasianwidth@0.2.0` |
| [jonathanong/ee-first](https://github.com/jonathanong/ee-first) | MIT | `ee-first@1.1.1` |
| [kilian/electron-to-chromium](https://github.com/kilian/electron-to-chromium) | ISC | `electron-to-chromium@1.5.244` |
| [mathiasbynens/emoji-regex](https://github.com/mathiasbynens/emoji-regex) | MIT | `emoji-regex@10.6.0`, `emoji-regex@8.0.0`, `emoji-regex@9.2.2` |
| [pillarjs/encodeurl](https://github.com/pillarjs/encodeurl) | MIT | `encodeurl@2.0.3` |
| [enquirer/enquirer](https://github.com/enquirer/enquirer) | MIT | `enquirer@2.4.1` |
| [fb55/entities](https://github.com/fb55/entities) | BSD-2-Clause | `entities@4.5.0`, `entities@7.0.1`, `entities@8.1.0` |
| [sindresorhus/environment](https://github.com/sindresorhus/environment) | MIT | `environment@1.1.0` |
| [qix-/node-error-ex](https://github.com/qix-/node-error-ex) | MIT | `error-ex@1.3.4` |
| [ljharb/es-abstract](https://github.com/ljharb/es-abstract) | MIT | `es-abstract@1.24.0` |
| [ljharb/es-define-property](https://github.com/ljharb/es-define-property) | MIT | `es-define-property@1.0.1` |
| [ljharb/es-errors](https://github.com/ljharb/es-errors) | MIT | `es-errors@1.3.0` |
| [es-shims/iterator-helpers](https://github.com/es-shims/iterator-helpers) | MIT | `es-iterator-helpers@1.2.1` |
| [ljharb/es-object-atoms](https://github.com/ljharb/es-object-atoms) | MIT | `es-object-atoms@1.1.1` |
| [es-shims/es-set-tostringtag](https://github.com/es-shims/es-set-tostringtag) | MIT | `es-set-tostringtag@2.1.0` |
| [ljharb/es-shim-unscopables](https://github.com/ljharb/es-shim-unscopables) | MIT | `es-shim-unscopables@1.1.0` |
| [ljharb/es-to-primitive](https://github.com/ljharb/es-to-primitive) | MIT | `es-to-primitive@1.3.0` |
| [lukeed/escalade](https://github.com/lukeed/escalade) | MIT | `escalade@3.2.0` |
| [component/escape-html](https://github.com/component/escape-html) | MIT | `escape-html@1.0.3` |
| [sindresorhus/escape-string-regexp](https://github.com/sindresorhus/escape-string-regexp) | MIT | `escape-string-regexp@1.0.5`, `escape-string-regexp@4.0.0` |
| [import-js/eslint-plugin-import](https://github.com/import-js/eslint-plugin-import) | MIT | `eslint-import-resolver-node@0.3.9`, `eslint-module-utils@2.12.1` |
| [eslint/eslint-scope](https://github.com/eslint/eslint-scope) | BSD-2-Clause | `eslint-scope@7.2.2` |
| [eslint/eslint-visitor-keys](https://github.com/eslint/eslint-visitor-keys) | Apache-2.0 | `eslint-visitor-keys@3.4.3` |
| [eslint/espree](https://github.com/eslint/espree) | BSD-2-Clause | `espree@9.6.1` |
| [jquery/esprima](https://github.com/jquery/esprima) | BSD-2-Clause | `esprima@4.0.1` |
| [estools/esquery](https://github.com/estools/esquery) | BSD-3-Clause | `esquery@1.6.0` |
| [estools/esrecurse](https://github.com/estools/esrecurse) | BSD-2-Clause | `esrecurse@4.3.0` |
| [estools/estraverse](https://github.com/estools/estraverse) | BSD-2-Clause | `estraverse@5.3.0` |
| [Rich-Harris/estree-walker](https://github.com/Rich-Harris/estree-walker) | MIT | `estree-walker@3.0.3` |
| [estools/esutils](https://github.com/estools/esutils) | BSD-2-Clause | `esutils@2.0.3` |
| [jshttp/etag](https://github.com/jshttp/etag) | MIT | `etag@1.8.1` |
| [primus/eventemitter3](https://github.com/primus/eventemitter3) | MIT | `eventemitter3@5.0.1` |
| [rexxars/eventsource-parser](https://github.com/rexxars/eventsource-parser) | MIT | `eventsource-parser@3.1.1` |
| [EventSource/eventsource](https://github.com/EventSource/eventsource) | MIT | `eventsource@3.0.7` |
| [sindresorhus/execa](https://github.com/sindresorhus/execa) | MIT | `execa@5.1.1`, `execa@8.0.1` |
| [express-rate-limit/express-rate-limit](https://github.com/express-rate-limit/express-rate-limit) | MIT | `express-rate-limit@7.5.1` |
| [expressjs/express](https://github.com/expressjs/express) | MIT | `express@5.3.0` |
| [vilic/extendable-error](https://github.com/vilic/extendable-error) | MIT | `extendable-error@0.1.7` |
| [mrkmg/node-external-editor](https://github.com/mrkmg/node-external-editor) | MIT | `external-editor@3.1.0` |
| [epoberezkin/fast-deep-equal](https://github.com/epoberezkin/fast-deep-equal) | MIT | `fast-deep-equal@3.1.3` |
| [mrmlnc/fast-glob](https://github.com/mrmlnc/fast-glob) | MIT | `fast-glob@3.3.1`, `fast-glob@3.3.3` |
| [epoberezkin/fast-json-stable-stringify](https://github.com/epoberezkin/fast-json-stable-stringify) | MIT | `fast-json-stable-stringify@2.1.0` |
| [hiddentao/fast-levenshtein](https://github.com/hiddentao/fast-levenshtein) | MIT | `fast-levenshtein@2.0.6` |
| [fastify/fast-uri](https://github.com/fastify/fast-uri) | BSD-3-Clause | `fast-uri@3.1.0` |
| [mcollina/fastq](https://github.com/mcollina/fastq) | ISC | `fastq@1.19.1` |
| [thecodrr/fdir](https://github.com/thecodrr/fdir) | MIT | `fdir@6.5.0` |
| [sindresorhus/figures](https://github.com/sindresorhus/figures) | MIT | `figures@3.2.0` |
| [royriojas/file-entry-cache](https://github.com/royriojas/file-entry-cache) | MIT | `file-entry-cache@6.0.1` |
| [jonschlinkert/fill-range](https://github.com/jonschlinkert/fill-range) | MIT | `fill-range@7.1.1` |
| [pillarjs/finalhandler](https://github.com/pillarjs/finalhandler) | MIT | `finalhandler@2.1.1` |
| [sindresorhus/find-up](https://github.com/sindresorhus/find-up) | MIT | `find-up@4.1.0`, `find-up@5.0.0` |
| [userquin/fix-dts-default-cjs-exports](https://github.com/userquin/fix-dts-default-cjs-exports) | MIT | `fix-dts-default-cjs-exports@1.0.1` |
| [jaredwray/flat-cache](https://github.com/jaredwray/flat-cache) | MIT | `flat-cache@3.2.0` |
| [WebReflection/flatted](https://github.com/WebReflection/flatted) | ISC | `flatted@3.3.3` |
| [Raynos/for-each](https://github.com/Raynos/for-each) | MIT | `for-each@0.3.5` |
| [tapjs/foreground-child](https://github.com/tapjs/foreground-child) | ISC | `foreground-child@3.3.1` |
| [jshttp/forwarded](https://github.com/jshttp/forwarded) | MIT | `forwarded@0.2.0` |
| [rawify/Fraction.js](https://github.com/rawify/Fraction.js) | MIT | `fraction.js@4.3.7` |
| [jshttp/fresh](https://github.com/jshttp/fresh) | MIT | `fresh@2.0.0` |
| [isaacs/fs.realpath](https://github.com/isaacs/fs.realpath) | ISC | `fs.realpath@1.0.0` |
| [fsevents/fsevents](https://github.com/fsevents/fsevents) | MIT | `fsevents@2.3.2`, `fsevents@2.3.3` |
| [Raynos/function-bind](https://github.com/Raynos/function-bind) | MIT | `function-bind@1.1.2` |
| [es-shims/Function.prototype.name](https://github.com/es-shims/Function.prototype.name) | MIT | `function.prototype.name@1.1.8` |
| [inspect-js/functions-have-names](https://github.com/inspect-js/functions-have-names) | MIT | `functions-have-names@1.2.3` |
| [TimothyGu/generator-function](https://github.com/TimothyGu/generator-function) | MIT | `generator-function@2.0.1` |
| [stefanpenner/get-caller-file](https://github.com/stefanpenner/get-caller-file) | ISC | `get-caller-file@2.0.5` |
| [sindresorhus/get-east-asian-width](https://github.com/sindresorhus/get-east-asian-width) | MIT | `get-east-asian-width@1.4.0` |
| [chaijs/get-func-name](https://github.com/chaijs/get-func-name) | MIT | `get-func-name@2.0.2` |
| [ljharb/get-intrinsic](https://github.com/ljharb/get-intrinsic) | MIT | `get-intrinsic@1.3.0` |
| [ljharb/get-proto](https://github.com/ljharb/get-proto) | MIT | `get-proto@1.0.1` |
| [sindresorhus/get-stream](https://github.com/sindresorhus/get-stream) | MIT | `get-stream@6.0.1`, `get-stream@8.0.1` |
| [inspect-js/get-symbol-description](https://github.com/inspect-js/get-symbol-description) | MIT | `get-symbol-description@1.1.0` |
| [gulpjs/glob-parent](https://github.com/gulpjs/glob-parent) | ISC | `glob-parent@5.1.2`, `glob-parent@6.0.2` |
| [isaacs/node-glob](https://github.com/isaacs/node-glob) | ISC | `glob@10.4.5`, `glob@7.2.3` |
| [sindresorhus/global-dirs](https://github.com/sindresorhus/global-dirs) | MIT | `global-dirs@0.1.1` |
| [sindresorhus/globals](https://github.com/sindresorhus/globals) | MIT | `globals@13.24.0` |
| [ljharb/System.global](https://github.com/ljharb/System.global) | MIT | `globalthis@1.0.4` |
| [sindresorhus/globby](https://github.com/sindresorhus/globby) | MIT | `globby@11.1.0` |
| [ljharb/gopd](https://github.com/ljharb/gopd) | MIT | `gopd@1.2.0` |
| [isaacs/node-graceful-fs](https://github.com/isaacs/node-graceful-fs) | ISC | `graceful-fs@4.2.11` |
| [flmnt/graphemer](https://github.com/flmnt/graphemer) | MIT | `graphemer@1.4.0` |
| [sindresorhus/hard-rejection](https://github.com/sindresorhus/hard-rejection) | MIT | `hard-rejection@2.1.0` |
| [ljharb/has-bigints](https://github.com/ljharb/has-bigints) | MIT | `has-bigints@1.1.0` |
| [sindresorhus/has-flag](https://github.com/sindresorhus/has-flag) | MIT | `has-flag@4.0.0` |
| [inspect-js/has-property-descriptors](https://github.com/inspect-js/has-property-descriptors) | MIT | `has-property-descriptors@1.0.2` |
| [inspect-js/has-proto](https://github.com/inspect-js/has-proto) | MIT | `has-proto@1.2.0` |
| [inspect-js/has-symbols](https://github.com/inspect-js/has-symbols) | MIT | `has-symbols@1.1.0` |
| [inspect-js/has-tostringtag](https://github.com/inspect-js/has-tostringtag) | MIT | `has-tostringtag@1.0.2` |
| [inspect-js/hasOwn](https://github.com/inspect-js/hasOwn) | MIT | `hasown@2.0.2` |
| [npm/hosted-git-info](https://github.com/npm/hosted-git-info) | ISC | `hosted-git-info@2.8.9`, `hosted-git-info@4.1.0` |
| [fb55/htmlparser2](https://github.com/fb55/htmlparser2) | MIT | `htmlparser2@10.1.0`, `htmlparser2@12.0.0` |
| [jshttp/http-errors](https://github.com/jshttp/http-errors) | MIT | `http-errors@2.0.1` |
| [RienNeVaPlus/human-id](https://github.com/RienNeVaPlus/human-id) | MIT | `human-id@4.1.2` |
| [ehmicky/human-signals](https://github.com/ehmicky/human-signals) | Apache-2.0 | `human-signals@2.1.0`, `human-signals@5.0.0` |
| [ashtuchkin/iconv-lite](https://github.com/ashtuchkin/iconv-lite) | MIT | `iconv-lite@0.4.24` |
| [pillarjs/iconv-lite](https://github.com/pillarjs/iconv-lite) | MIT | `iconv-lite@0.7.0`, `iconv-lite@0.7.3` |
| [kaelzhang/node-ignore](https://github.com/kaelzhang/node-ignore) | MIT | `ignore@5.3.2` |
| [sindresorhus/import-fresh](https://github.com/sindresorhus/import-fresh) | MIT | `import-fresh@3.3.1` |
| [jensyt/imurmurhash-js](https://github.com/jensyt/imurmurhash-js) | MIT | `imurmurhash@0.1.4` |
| [sindresorhus/indent-string](https://github.com/sindresorhus/indent-string) | MIT | `indent-string@4.0.0` |
| [npm/inflight](https://github.com/npm/inflight) | ISC | `inflight@1.0.6` |
| [isaacs/inherits](https://github.com/isaacs/inherits) | ISC | `inherits@2.0.4` |
| [isaacs/ini](https://github.com/isaacs/ini) | ISC | `ini@1.3.8` |
| [ljharb/internal-slot](https://github.com/ljharb/internal-slot) | MIT | `internal-slot@1.1.0` |
| [whitequark/ipaddr.js](https://github.com/whitequark/ipaddr.js) | MIT | `ipaddr.js@1.9.1` |
| [inspect-js/is-array-buffer](https://github.com/inspect-js/is-array-buffer) | MIT | `is-array-buffer@3.0.5` |
| [qix-/node-is-arrayish](https://github.com/qix-/node-is-arrayish) | MIT | `is-arrayish@0.2.1` |
| [inspect-js/is-async-function](https://github.com/inspect-js/is-async-function) | MIT | `is-async-function@2.1.1` |
| [inspect-js/is-bigint](https://github.com/inspect-js/is-bigint) | MIT | `is-bigint@1.1.0` |
| [sindresorhus/is-binary-path](https://github.com/sindresorhus/is-binary-path) | MIT | `is-binary-path@2.1.0` |
| [inspect-js/is-boolean-object](https://github.com/inspect-js/is-boolean-object) | MIT | `is-boolean-object@1.2.2` |
| [inspect-js/is-callable](https://github.com/inspect-js/is-callable) | MIT | `is-callable@1.2.7` |
| [inspect-js/is-core-module](https://github.com/inspect-js/is-core-module) | MIT | `is-core-module@2.16.1` |
| [inspect-js/is-data-view](https://github.com/inspect-js/is-data-view) | MIT | `is-data-view@1.0.2` |
| [inspect-js/is-date-object](https://github.com/inspect-js/is-date-object) | MIT | `is-date-object@1.1.0` |
| [jonschlinkert/is-extglob](https://github.com/jonschlinkert/is-extglob) | MIT | `is-extglob@2.1.1` |
| [inspect-js/is-finalizationregistry](https://github.com/inspect-js/is-finalizationregistry) | MIT | `is-finalizationregistry@1.1.1` |
| [sindresorhus/is-fullwidth-code-point](https://github.com/sindresorhus/is-fullwidth-code-point) | MIT | `is-fullwidth-code-point@3.0.0`, `is-fullwidth-code-point@4.0.0`, `is-fullwidth-code-point@5.1.0` |
| [inspect-js/is-generator-function](https://github.com/inspect-js/is-generator-function) | MIT | `is-generator-function@1.1.2` |
| [micromatch/is-glob](https://github.com/micromatch/is-glob) | MIT | `is-glob@4.0.3` |
| [inspect-js/is-map](https://github.com/inspect-js/is-map) | MIT | `is-map@2.0.3` |
| [inspect-js/is-negative-zero](https://github.com/inspect-js/is-negative-zero) | MIT | `is-negative-zero@2.0.3` |
| [inspect-js/is-number-object](https://github.com/inspect-js/is-number-object) | MIT | `is-number-object@1.1.1` |
| [jonschlinkert/is-number](https://github.com/jonschlinkert/is-number) | MIT | `is-number@7.0.0` |
| [sindresorhus/is-obj](https://github.com/sindresorhus/is-obj) | MIT | `is-obj@2.0.0` |
| [sindresorhus/is-path-inside](https://github.com/sindresorhus/is-path-inside) | MIT | `is-path-inside@3.0.3` |
| [sindresorhus/is-plain-obj](https://github.com/sindresorhus/is-plain-obj) | MIT | `is-plain-obj@1.1.0` |
| [jonschlinkert/is-plain-object](https://github.com/jonschlinkert/is-plain-object) | MIT | `is-plain-object@5.1.0` |
| [then/is-promise](https://github.com/then/is-promise) | MIT | `is-promise@4.0.0` |
| [inspect-js/is-regex](https://github.com/inspect-js/is-regex) | MIT | `is-regex@1.2.1` |
| [inspect-js/is-set](https://github.com/inspect-js/is-set) | MIT | `is-set@2.0.3` |
| [inspect-js/is-shared-array-buffer](https://github.com/inspect-js/is-shared-array-buffer) | MIT | `is-shared-array-buffer@1.0.4` |
| [sindresorhus/is-stream](https://github.com/sindresorhus/is-stream) | MIT | `is-stream@2.0.1`, `is-stream@3.0.0` |
| [inspect-js/is-string](https://github.com/inspect-js/is-string) | MIT | `is-string@1.1.1` |
| [inspect-js/is-symbol](https://github.com/inspect-js/is-symbol) | MIT | `is-symbol@1.1.1` |
| [sindresorhus/is-text-path](https://github.com/sindresorhus/is-text-path) | MIT | `is-text-path@2.0.0` |
| [inspect-js/is-typed-array](https://github.com/inspect-js/is-typed-array) | MIT | `is-typed-array@1.1.15` |
| [inspect-js/is-weakmap](https://github.com/inspect-js/is-weakmap) | MIT | `is-weakmap@2.0.2` |
| [inspect-js/is-weakref](https://github.com/inspect-js/is-weakref) | MIT | `is-weakref@1.1.1` |
| [inspect-js/is-weakset](https://github.com/inspect-js/is-weakset) | MIT | `is-weakset@2.0.4` |
| [jonschlinkert/is-windows](https://github.com/jonschlinkert/is-windows) | MIT | `is-windows@1.0.2` |
| [juliangruber/isarray](https://github.com/juliangruber/isarray) | MIT | `isarray@2.0.5` |
| [isaacs/isexe](https://github.com/isaacs/isexe) | ISC | `isexe@2.0.0` |
| [ljharb/Iterator.prototype](https://github.com/ljharb/Iterator.prototype) | MIT | `iterator.prototype@1.1.5` |
| [isaacs/jackspeak](https://github.com/isaacs/jackspeak) | BlueOak-1.0.0 | `jackspeak@3.4.3` |
| [unjs/jiti](https://github.com/unjs/jiti) | MIT | `jiti@1.21.7` |
| [egoist/joycon](https://github.com/egoist/joycon) | MIT | `joycon@3.1.1` |
| [lydell/js-tokens](https://github.com/lydell/js-tokens) | MIT | `js-tokens@4.0.0`, `js-tokens@9.0.1` |
| [nodeca/js-yaml](https://github.com/nodeca/js-yaml) | MIT | `js-yaml@3.14.1`, `js-yaml@4.1.0` |
| [dominictarr/json-buffer](https://github.com/dominictarr/json-buffer) | MIT | `json-buffer@3.0.1` |
| [npm/json-parse-even-better-errors](https://github.com/npm/json-parse-even-better-errors) | MIT | `json-parse-even-better-errors@2.3.1` |
| [epoberezkin/json-schema-traverse](https://github.com/epoberezkin/json-schema-traverse) | MIT | `json-schema-traverse@0.4.1`, `json-schema-traverse@1.0.0` |
| [samn/json-stable-stringify](https://github.com/samn/json-stable-stringify) | MIT | `json-stable-stringify-without-jsonify@1.0.1` |
| [json5/json5](https://github.com/json5/json5) | MIT | `json5@1.0.2` |
| [jprichardson/node-jsonfile](https://github.com/jprichardson/node-jsonfile) | MIT | `jsonfile@4.0.0`, `jsonfile@6.2.0` |
| [creationix/jsonparse](https://github.com/creationix/jsonparse) | MIT | `jsonparse@1.3.1` |
| [dominictarr/JSONStream](https://github.com/dominictarr/JSONStream) | (MIT OR Apache-2.0) | `JSONStream@1.3.5` |
| [jsx-eslint/jsx-ast-utils](https://github.com/jsx-eslint/jsx-ast-utils) | MIT | `jsx-ast-utils@3.3.5` |
| [jaredwray/keyv](https://github.com/jaredwray/keyv) | MIT | `keyv@4.5.4` |
| [jonschlinkert/kind-of](https://github.com/jonschlinkert/kind-of) | MIT | `kind-of@6.0.3` |
| [mattcg/language-subtag-registry](https://github.com/mattcg/language-subtag-registry) | CC0-1.0 | `language-subtag-registry@0.3.23` |
| [mattcg/language-tags](https://github.com/mattcg/language-tags) | MIT | `language-tags@1.0.9` |
| [apostrophecms/apostrophe](https://github.com/apostrophecms/apostrophe) | MIT | `launder@1.7.1` |
| [gkz/levn](https://github.com/gkz/levn) | MIT | `levn@0.4.1` |
| [antonk52/lilconfig](https://github.com/antonk52/lilconfig) | MIT | `lilconfig@3.1.3` |
| [eventualbuddha/lines-and-columns](https://github.com/eventualbuddha/lines-and-columns) | MIT | `lines-and-columns@1.2.4` |
| [markdown-it/linkify-it](https://github.com/markdown-it/linkify-it) | MIT | `linkify-it@5.0.0` |
| [nfrasser/linkifyjs](https://github.com/nfrasser/linkifyjs) | MIT | `linkifyjs@4.3.2` |
| [listr2/listr2](https://github.com/listr2/listr2) | MIT | `listr2@8.3.3` |
| [egoist/load-tsconfig](https://github.com/egoist/load-tsconfig) | MIT | `load-tsconfig@0.2.5` |
| [antfu/local-pkg](https://github.com/antfu/local-pkg) | MIT | `local-pkg@0.5.1` |
| [sindresorhus/locate-path](https://github.com/sindresorhus/locate-path) | MIT | `locate-path@5.0.0`, `locate-path@6.0.0` |
| [lodash/lodash](https://github.com/lodash/lodash) | MIT | `lodash@4.17.21`, `lodash.camelcase@4.3.0`, `lodash.defaults@4.2.0`, `lodash.isarguments@3.1.0`, `lodash.isfunction@3.0.9`, `lodash.isplainobject@4.0.6`, `lodash.kebabcase@4.1.1`, `lodash.merge@4.6.2`, `lodash.mergewith@4.6.2`, `lodash.snakecase@4.1.1`, `lodash.sortby@4.7.0`, `lodash.startcase@4.4.0`, `lodash.uniq@4.5.0`, `lodash.upperfirst@4.3.1` |
| [sindresorhus/log-update](https://github.com/sindresorhus/log-update) | MIT | `log-update@6.1.0` |
| [zertosh/loose-envify](https://github.com/zertosh/loose-envify) | MIT | `loose-envify@1.4.0` |
| [chaijs/loupe](https://github.com/chaijs/loupe) | MIT | `loupe@2.3.7` |
| [isaacs/node-lru-cache](https://github.com/isaacs/node-lru-cache) | ISC | `lru-cache@10.4.3`, `lru-cache@6.0.0` |
| [Rich-Harris/magic-string](https://github.com/Rich-Harris/magic-string) | MIT | `magic-string@0.30.21` |
| [sindresorhus/map-obj](https://github.com/sindresorhus/map-obj) | MIT | `map-obj@1.0.1`, `map-obj@4.3.0` |
| [es-shims/math-intrinsics](https://github.com/es-shims/math-intrinsics) | MIT | `math-intrinsics@1.1.0` |
| [markdown-it/mdurl](https://github.com/markdown-it/mdurl) | MIT | `mdurl@2.0.0` |
| [jshttp/media-typer](https://github.com/jshttp/media-typer) | MIT | `media-typer@1.1.1` |
| [sindresorhus/meow](https://github.com/sindresorhus/meow) | MIT | `meow@12.1.1`, `meow@8.1.2` |
| [sindresorhus/merge-descriptors](https://github.com/sindresorhus/merge-descriptors) | MIT | `merge-descriptors@2.0.0` |
| [grncdr/merge-stream](https://github.com/grncdr/merge-stream) | MIT | `merge-stream@2.0.0` |
| [teambition/merge2](https://github.com/teambition/merge2) | MIT | `merge2@1.4.1` |
| [micromatch/micromatch](https://github.com/micromatch/micromatch) | MIT | `micromatch@4.0.8` |
| [jshttp/mime-db](https://github.com/jshttp/mime-db) | MIT | `mime-db@1.54.0` |
| [jshttp/mime-types](https://github.com/jshttp/mime-types) | MIT | `mime-types@3.0.2` |
| [sindresorhus/mimic-fn](https://github.com/sindresorhus/mimic-fn) | MIT | `mimic-fn@2.1.0`, `mimic-fn@4.0.0` |
| [sindresorhus/mimic-function](https://github.com/sindresorhus/mimic-function) | MIT | `mimic-function@5.0.1` |
| [thejameskyle/min-indent](https://github.com/thejameskyle/min-indent) | MIT | `min-indent@1.0.1` |
| [isaacs/minimatch](https://github.com/isaacs/minimatch) | ISC | `minimatch@3.1.2`, `minimatch@9.0.3`, `minimatch@9.0.5` |
| [vadimdemedes/minimist-options](https://github.com/vadimdemedes/minimist-options) | MIT | `minimist-options@4.1.0` |
| [minimistjs/minimist](https://github.com/minimistjs/minimist) | MIT | `minimist@1.2.8` |
| [isaacs/minipass](https://github.com/isaacs/minipass) | ISC | `minipass@7.1.2` |
| [unjs/mlly](https://github.com/unjs/mlly) | MIT | `mlly@1.8.0` |
| [lukeed/mri](https://github.com/lukeed/mri) | MIT | `mri@1.2.0` |
| [vercel/ms](https://github.com/vercel/ms) | MIT | `ms@2.1.3` |
| [npm/mute-stream](https://github.com/npm/mute-stream) | ISC | `mute-stream@1.0.0` |
| [normalize/mz](https://github.com/normalize/mz) | MIT | `mz@2.7.0` |
| [ai/nanoid](https://github.com/ai/nanoid) | MIT | `nanoid@3.3.11`, `nanoid@3.3.15`, `nanoid@3.3.20` |
| [litejs/natural-compare-lite](https://github.com/litejs/natural-compare-lite) | MIT | `natural-compare@1.4.0` |
| [jshttp/negotiator](https://github.com/jshttp/negotiator) | MIT | `negotiator@1.1.0` |
| [chicoxyzzy/node-releases](https://github.com/chicoxyzzy/node-releases) | MIT | `node-releases@2.0.27` |
| [npm/normalize-package-data](https://github.com/npm/normalize-package-data) | BSD-2-Clause | `normalize-package-data@2.5.0`, `normalize-package-data@3.0.3` |
| [jonschlinkert/normalize-path](https://github.com/jonschlinkert/normalize-path) | MIT | `normalize-path@3.0.0` |
| [jamestalmage/normalize-range](https://github.com/jamestalmage/normalize-range) | MIT | `normalize-range@0.1.2` |
| [sindresorhus/npm-run-path](https://github.com/sindresorhus/npm-run-path) | MIT | `npm-run-path@4.0.1`, `npm-run-path@5.3.0` |
| [sindresorhus/object-assign](https://github.com/sindresorhus/object-assign) | MIT | `object-assign@4.1.1` |
| [puleos/object-hash](https://github.com/puleos/object-hash) | MIT | `object-hash@3.0.0` |
| [inspect-js/object-inspect](https://github.com/inspect-js/object-inspect) | MIT | `object-inspect@1.13.4` |
| [ljharb/object-keys](https://github.com/ljharb/object-keys) | MIT | `object-keys@1.1.1` |
| [ljharb/object.assign](https://github.com/ljharb/object.assign) | MIT | `object.assign@4.1.7` |
| [es-shims/Object.entries](https://github.com/es-shims/Object.entries) | MIT | `object.entries@1.1.9` |
| [es-shims/Object.fromEntries](https://github.com/es-shims/Object.fromEntries) | MIT | `object.fromentries@2.0.8` |
| [es-shims/Object.groupBy](https://github.com/es-shims/Object.groupBy) | MIT | `object.groupby@1.0.3` |
| [es-shims/Object.values](https://github.com/es-shims/Object.values) | MIT | `object.values@1.2.1` |
| [jshttp/on-finished](https://github.com/jshttp/on-finished) | MIT | `on-finished@2.4.2` |
| [isaacs/once](https://github.com/isaacs/once) | ISC | `once@1.4.0` |
| [sindresorhus/onetime](https://github.com/sindresorhus/onetime) | MIT | `onetime@5.1.2`, `onetime@6.0.0`, `onetime@7.0.0` |
| [gkz/optionator](https://github.com/gkz/optionator) | MIT | `optionator@0.9.4` |
| [marijnh/orderedmap](https://github.com/marijnh/orderedmap) | MIT | `orderedmap@2.1.1` |
| [sindresorhus/os-tmpdir](https://github.com/sindresorhus/os-tmpdir) | MIT | `os-tmpdir@1.0.2` |
| [cspotcode/outdent](https://github.com/cspotcode/outdent) | MIT | `outdent@0.5.0` |
| [ljharb/own-keys](https://github.com/ljharb/own-keys) | MIT | `own-keys@1.0.1` |
| [sindresorhus/p-filter](https://github.com/sindresorhus/p-filter) | MIT | `p-filter@2.1.0` |
| [sindresorhus/p-limit](https://github.com/sindresorhus/p-limit) | MIT | `p-limit@2.3.0`, `p-limit@3.1.0`, `p-limit@5.0.0` |
| [sindresorhus/p-locate](https://github.com/sindresorhus/p-locate) | MIT | `p-locate@4.1.0`, `p-locate@5.0.0` |
| [sindresorhus/p-map](https://github.com/sindresorhus/p-map) | MIT | `p-map@2.1.0` |
| [sindresorhus/p-try](https://github.com/sindresorhus/p-try) | MIT | `p-try@2.2.0` |
| [isaacs/package-json-from-dist](https://github.com/isaacs/package-json-from-dist) | BlueOak-1.0.0 | `package-json-from-dist@1.0.1` |
| [antfu-collective/package-manager-detector](https://github.com/antfu-collective/package-manager-detector) | MIT | `package-manager-detector@0.2.11` |
| [sindresorhus/parent-module](https://github.com/sindresorhus/parent-module) | MIT | `parent-module@1.0.1` |
| [sindresorhus/parse-json](https://github.com/sindresorhus/parse-json) | MIT | `parse-json@5.2.0` |
| [albell/parse-srcset](https://github.com/albell/parse-srcset) | MIT | `parse-srcset@1.0.2` |
| [pillarjs/parseurl](https://github.com/pillarjs/parseurl) | MIT | `parseurl@1.3.3` |
| [sindresorhus/path-exists](https://github.com/sindresorhus/path-exists) | MIT | `path-exists@4.0.0` |
| [sindresorhus/path-is-absolute](https://github.com/sindresorhus/path-is-absolute) | MIT | `path-is-absolute@1.0.1` |
| [sindresorhus/path-key](https://github.com/sindresorhus/path-key) | MIT | `path-key@3.1.1`, `path-key@4.0.0` |
| [jbgutierrez/path-parse](https://github.com/jbgutierrez/path-parse) | MIT | `path-parse@1.0.7` |
| [isaacs/path-scurry](https://github.com/isaacs/path-scurry) | BlueOak-1.0.0 | `path-scurry@1.11.1` |
| [pillarjs/path-to-regexp](https://github.com/pillarjs/path-to-regexp) | MIT | `path-to-regexp@8.4.2` |
| [sindresorhus/path-type](https://github.com/sindresorhus/path-type) | MIT | `path-type@4.0.0` |
| [unjs/pathe](https://github.com/unjs/pathe) | MIT | `pathe@1.1.2`, `pathe@2.0.3` |
| [chaijs/pathval](https://github.com/chaijs/pathval) | MIT | `pathval@1.1.1` |
| [alexeyraspopov/picocolors](https://github.com/alexeyraspopov/picocolors) | ISC | `picocolors@1.1.1` |
| [micromatch/picomatch](https://github.com/micromatch/picomatch) | MIT | `picomatch@2.3.1`, `picomatch@4.0.3` |
| [simonepri/pidtree](https://github.com/simonepri/pidtree) | MIT | `pidtree@0.6.0` |
| [sindresorhus/pify](https://github.com/sindresorhus/pify) | MIT | `pify@2.3.0`, `pify@4.0.1` |
| [danez/pirates](https://github.com/danez/pirates) | MIT | `pirates@4.0.7` |
| [crouchcd/pkce-challenge](https://github.com/crouchcd/pkce-challenge) | MIT | `pkce-challenge@5.0.2` |
| [unjs/pkg-types](https://github.com/unjs/pkg-types) | MIT | `pkg-types@1.3.1` |
| [microsoft/playwright](https://github.com/microsoft/playwright) | Apache-2.0 | `playwright@1.61.0`, `playwright-core@1.61.0` |
| [ljharb/possible-typed-array-names](https://github.com/ljharb/possible-typed-array-names) | MIT | `possible-typed-array-names@1.1.0` |
| [postcss/postcss-import](https://github.com/postcss/postcss-import) | MIT | `postcss-import@15.1.0` |
| [postcss/postcss-js](https://github.com/postcss/postcss-js) | MIT | `postcss-js@4.1.0` |
| [postcss/postcss-load-config](https://github.com/postcss/postcss-load-config) | MIT | `postcss-load-config@6.0.1` |
| [postcss/postcss-nested](https://github.com/postcss/postcss-nested) | MIT | `postcss-nested@6.2.0` |
| [postcss/postcss-selector-parser](https://github.com/postcss/postcss-selector-parser) | MIT | `postcss-selector-parser@6.0.10`, `postcss-selector-parser@6.1.2` |
| [TrySound/postcss-value-parser](https://github.com/TrySound/postcss-value-parser) | MIT | `postcss-value-parser@4.2.0` |
| [gkz/prelude-ls](https://github.com/gkz/prelude-ls) | MIT | `prelude-ls@1.2.1` |
| [facebook/prop-types](https://github.com/facebook/prop-types) | MIT | `prop-types@15.8.1` |
| [prosemirror/prosemirror-changeset](https://github.com/prosemirror/prosemirror-changeset) | MIT | `prosemirror-changeset@2.3.1` |
| [prosemirror/prosemirror-collab](https://github.com/prosemirror/prosemirror-collab) | MIT | `prosemirror-collab@1.3.1` |
| [prosemirror/prosemirror-commands](https://github.com/prosemirror/prosemirror-commands) | MIT | `prosemirror-commands@1.7.1` |
| [prosemirror/prosemirror-dropcursor](https://github.com/prosemirror/prosemirror-dropcursor) | MIT | `prosemirror-dropcursor@1.8.2` |
| [prosemirror/prosemirror-gapcursor](https://github.com/prosemirror/prosemirror-gapcursor) | MIT | `prosemirror-gapcursor@1.4.0` |
| [prosemirror/prosemirror-history](https://github.com/prosemirror/prosemirror-history) | MIT | `prosemirror-history@1.5.0` |
| [prosemirror/prosemirror-inputrules](https://github.com/prosemirror/prosemirror-inputrules) | MIT | `prosemirror-inputrules@1.5.1` |
| [prosemirror/prosemirror-keymap](https://github.com/prosemirror/prosemirror-keymap) | MIT | `prosemirror-keymap@1.2.3` |
| [prosemirror/prosemirror-markdown](https://github.com/prosemirror/prosemirror-markdown) | MIT | `prosemirror-markdown@1.13.3` |
| [prosemirror/prosemirror-menu](https://github.com/prosemirror/prosemirror-menu) | MIT | `prosemirror-menu@1.2.5` |
| [prosemirror/prosemirror-model](https://github.com/prosemirror/prosemirror-model) | MIT | `prosemirror-model@1.25.4` |
| [prosemirror/prosemirror-schema-basic](https://github.com/prosemirror/prosemirror-schema-basic) | MIT | `prosemirror-schema-basic@1.2.4` |
| [prosemirror/prosemirror-schema-list](https://github.com/prosemirror/prosemirror-schema-list) | MIT | `prosemirror-schema-list@1.5.1` |
| [prosemirror/prosemirror-state](https://github.com/prosemirror/prosemirror-state) | MIT | `prosemirror-state@1.4.4` |
| [ProseMirror/prosemirror-tables](https://github.com/ProseMirror/prosemirror-tables) | MIT | `prosemirror-tables@1.8.5` |
| [prosemirror/prosemirror-transform](https://github.com/prosemirror/prosemirror-transform) | MIT | `prosemirror-transform@1.11.0` |
| [prosemirror/prosemirror-view](https://github.com/prosemirror/prosemirror-view) | MIT | `prosemirror-view@1.41.5` |
| [jshttp/proxy-addr](https://github.com/jshttp/proxy-addr) | MIT | `proxy-addr@2.0.8` |
| [mathiasbynens/punycode.js](https://github.com/mathiasbynens/punycode.js) | MIT | `punycode@2.3.1`, `punycode.js@2.3.1` |
| [ljharb/qs](https://github.com/ljharb/qs) | BSD-3-Clause | `qs@6.17.1` |
| [quansync-dev/quansync](https://github.com/quansync-dev/quansync) | MIT | `quansync@0.2.11` |
| [feross/queue-microtask](https://github.com/feross/queue-microtask) | MIT | `queue-microtask@1.2.3` |
| [jshttp/range-parser](https://github.com/jshttp/range-parser) | MIT | `range-parser@1.3.0` |
| [stream-utils/raw-body](https://github.com/stream-utils/raw-body) | MIT | `raw-body@3.0.2` |
| [TrySound/read-cache](https://github.com/TrySound/read-cache) | MIT | `read-cache@1.0.0` |
| [sindresorhus/read-pkg-up](https://github.com/sindresorhus/read-pkg-up) | MIT | `read-pkg-up@7.0.1` |
| [sindresorhus/read-pkg](https://github.com/sindresorhus/read-pkg) | MIT | `read-pkg@5.2.0` |
| [nodejs/readable-stream](https://github.com/nodejs/readable-stream) | MIT | `readable-stream@3.6.2` |
| [paulmillr/readdirp](https://github.com/paulmillr/readdirp) | MIT | `readdirp@3.6.0`, `readdirp@4.1.2` |
| [sindresorhus/redent](https://github.com/sindresorhus/redent) | MIT | `redent@3.0.0` |
| [NodeRedis/redis-errors](https://github.com/NodeRedis/redis-errors) | MIT | `redis-errors@1.2.0` |
| [NodeRedis/node-redis-parser](https://github.com/NodeRedis/node-redis-parser) | MIT | `redis-parser@3.0.0` |
| [es-shims/Reflect.getPrototypeOf](https://github.com/es-shims/Reflect.getPrototypeOf) | MIT | `reflect.getprototypeof@1.0.10` |
| [es-shims/RegExp.prototype.flags](https://github.com/es-shims/RegExp.prototype.flags) | MIT | `regexp.prototype.flags@1.5.4` |
| [troygoode/node-require-directory](https://github.com/troygoode/node-require-directory) | MIT | `require-directory@2.1.1` |
| [floatdrop/require-from-string](https://github.com/floatdrop/require-from-string) | MIT | `require-from-string@2.0.2` |
| [sindresorhus/resolve-from](https://github.com/sindresorhus/resolve-from) | MIT | `resolve-from@4.0.0`, `resolve-from@5.0.0` |
| [sindresorhus/resolve-global](https://github.com/sindresorhus/resolve-global) | MIT | `resolve-global@1.0.0` |
| [browserify/resolve](https://github.com/browserify/resolve) | MIT | `resolve@1.22.11`, `resolve@2.0.0-next.5` |
| [sindresorhus/restore-cursor](https://github.com/sindresorhus/restore-cursor) | MIT | `restore-cursor@5.1.0` |
| [mcollina/reusify](https://github.com/mcollina/reusify) | MIT | `reusify@1.1.0` |
| [davidmarkclements/rfdc](https://github.com/davidmarkclements/rfdc) | MIT | `rfdc@1.4.1` |
| [isaacs/rimraf](https://github.com/isaacs/rimraf) | ISC | `rimraf@3.0.2` |
| [marijnh/rope-sequence](https://github.com/marijnh/rope-sequence) | MIT | `rope-sequence@1.3.4` |
| [pillarjs/router](https://github.com/pillarjs/router) | MIT | `router@2.3.0` |
| [SBoudrias/run-async](https://github.com/SBoudrias/run-async) | MIT | `run-async@3.0.0` |
| [feross/run-parallel](https://github.com/feross/run-parallel) | MIT | `run-parallel@1.2.0` |
| [ljharb/safe-array-concat](https://github.com/ljharb/safe-array-concat) | MIT | `safe-array-concat@1.1.3` |
| [feross/safe-buffer](https://github.com/feross/safe-buffer) | MIT | `safe-buffer@5.2.1` |
| [ljharb/safe-push-apply](https://github.com/ljharb/safe-push-apply) | MIT | `safe-push-apply@1.0.0` |
| [ljharb/safe-regex-test](https://github.com/ljharb/safe-regex-test) | MIT | `safe-regex-test@1.1.0` |
| [ChALkeR/safer-buffer](https://github.com/ChALkeR/safer-buffer) | MIT | `safer-buffer@2.1.2` |
| [react/react](https://github.com/react/react) | MIT | `scheduler@0.28.0` |
| [npm/node-semver](https://github.com/npm/node-semver) | ISC | `semver@5.7.2`, `semver@6.3.1`, `semver@7.6.0`, `semver@7.7.3`, `semver@7.8.5`, `semver@7.8.6` |
| [pillarjs/send](https://github.com/pillarjs/send) | MIT | `send@1.2.1` |
| [expressjs/serve-static](https://github.com/expressjs/serve-static) | MIT | `serve-static@2.2.1` |
| [ljharb/set-function-length](https://github.com/ljharb/set-function-length) | MIT | `set-function-length@1.2.2` |
| [ljharb/set-function-name](https://github.com/ljharb/set-function-name) | MIT | `set-function-name@2.0.2` |
| [ljharb/set-proto](https://github.com/ljharb/set-proto) | MIT | `set-proto@1.0.0` |
| [wesleytodd/setprototypeof](https://github.com/wesleytodd/setprototypeof) | ISC | `setprototypeof@1.2.0` |
| [kevva/shebang-command](https://github.com/kevva/shebang-command) | MIT | `shebang-command@2.0.0` |
| [sindresorhus/shebang-regex](https://github.com/sindresorhus/shebang-regex) | MIT | `shebang-regex@3.0.0` |
| [ljharb/side-channel-list](https://github.com/ljharb/side-channel-list) | MIT | `side-channel-list@1.0.0`, `side-channel-list@1.0.1` |
| [ljharb/side-channel-map](https://github.com/ljharb/side-channel-map) | MIT | `side-channel-map@1.0.1` |
| [ljharb/side-channel-weakmap](https://github.com/ljharb/side-channel-weakmap) | MIT | `side-channel-weakmap@1.0.2` |
| [ljharb/side-channel](https://github.com/ljharb/side-channel) | MIT | `side-channel@1.1.0`, `side-channel@1.1.1` |
| [emilbayes/siginfo](https://github.com/emilbayes/siginfo) | ISC | `siginfo@2.0.0` |
| [tapjs/signal-exit](https://github.com/tapjs/signal-exit) | ISC | `signal-exit@3.0.7`, `signal-exit@4.1.0` |
| [sindresorhus/slash](https://github.com/sindresorhus/slash) | MIT | `slash@3.0.0` |
| [chalk/slice-ansi](https://github.com/chalk/slice-ansi) | MIT | `slice-ansi@5.0.0`, `slice-ansi@7.1.2` |
| [7rulnik/source-map-js](https://github.com/7rulnik/source-map-js) | BSD-3-Clause | `source-map-js@1.2.1` |
| [mozilla/source-map](https://github.com/mozilla/source-map) | BSD-3-Clause | `source-map@0.8.0-beta.0` |
| [thejameskyle/spawndamnit](https://github.com/thejameskyle/spawndamnit) | MIT | `spawndamnit@3.0.1` |
| [jslicense/spdx-correct.js](https://github.com/jslicense/spdx-correct.js) | Apache-2.0 | `spdx-correct@3.2.0` |
| [kemitchell/spdx-exceptions.json](https://github.com/kemitchell/spdx-exceptions.json) | CC-BY-3.0 | `spdx-exceptions@2.5.0` |
| [jslicense/spdx-expression-parse.js](https://github.com/jslicense/spdx-expression-parse.js) | MIT | `spdx-expression-parse@3.0.1` |
| [jslicense/spdx-license-ids](https://github.com/jslicense/spdx-license-ids) | CC0-1.0 | `spdx-license-ids@3.0.22` |
| [mcollina/split2](https://github.com/mcollina/split2) | ISC | `split2@3.2.2`, `split2@4.2.0` |
| [alexei/sprintf.js](https://github.com/alexei/sprintf.js) | BSD-3-Clause | `sprintf-js@1.0.3` |
| [shtylman/node-stackback](https://github.com/shtylman/node-stackback) | MIT | `stackback@0.0.2` |
| [luin/asCallback](https://github.com/luin/asCallback) | MIT | `standard-as-callback@2.1.0` |
| [jshttp/statuses](https://github.com/jshttp/statuses) | MIT | `statuses@2.0.2` |
| [unjs/std-env](https://github.com/unjs/std-env) | MIT | `std-env@3.10.0` |
| [ljharb/stop-iteration-iterator](https://github.com/ljharb/stop-iteration-iterator) | MIT | `stop-iteration-iterator@1.1.0` |
| [mccormicka/string-argv](https://github.com/mccormicka/string-argv) | MIT | `string-argv@0.3.2` |
| [sindresorhus/string-width](https://github.com/sindresorhus/string-width) | MIT | `string-width@4.2.3`, `string-width@5.1.2`, `string-width@7.2.0` |
| [mathiasbynens/String.prototype.includes](https://github.com/mathiasbynens/String.prototype.includes) | MIT | `string.prototype.includes@2.0.1` |
| [es-shims/String.prototype.matchAll](https://github.com/es-shims/String.prototype.matchAll) | MIT | `string.prototype.matchall@4.0.12` |
| [mathiasbynens/String.prototype.repeat](https://github.com/mathiasbynens/String.prototype.repeat) | MIT | `string.prototype.repeat@1.0.0` |
| [es-shims/String.prototype.trim](https://github.com/es-shims/String.prototype.trim) | MIT | `string.prototype.trim@1.2.10` |
| [es-shims/String.prototype.trimEnd](https://github.com/es-shims/String.prototype.trimEnd) | MIT | `string.prototype.trimend@1.0.9` |
| [es-shims/String.prototype.trimStart](https://github.com/es-shims/String.prototype.trimStart) | MIT | `string.prototype.trimstart@1.0.8` |
| [nodejs/string_decoder](https://github.com/nodejs/string_decoder) | MIT | `string_decoder@1.3.0` |
| [chalk/strip-ansi](https://github.com/chalk/strip-ansi) | MIT | `strip-ansi@6.0.1`, `strip-ansi@7.1.2` |
| [sindresorhus/strip-bom](https://github.com/sindresorhus/strip-bom) | MIT | `strip-bom@3.0.0` |
| [sindresorhus/strip-final-newline](https://github.com/sindresorhus/strip-final-newline) | MIT | `strip-final-newline@2.0.0`, `strip-final-newline@3.0.0` |
| [sindresorhus/strip-indent](https://github.com/sindresorhus/strip-indent) | MIT | `strip-indent@3.0.0` |
| [sindresorhus/strip-json-comments](https://github.com/sindresorhus/strip-json-comments) | MIT | `strip-json-comments@3.1.1` |
| [antfu/strip-literal](https://github.com/antfu/strip-literal) | MIT | `strip-literal@2.1.1` |
| [vercel/styled-jsx](https://github.com/vercel/styled-jsx) | MIT | `styled-jsx@5.1.6` |
| [alangpierce/sucrase](https://github.com/alangpierce/sucrase) | MIT | `sucrase@3.35.0` |
| [chalk/supports-color](https://github.com/chalk/supports-color) | MIT | `supports-color@7.2.0` |
| [inspect-js/node-supports-preserve-symlinks-flag](https://github.com/inspect-js/node-supports-preserve-symlinks-flag) | MIT | `supports-preserve-symlinks-flag@1.0.0` |
| [sindresorhus/term-size](https://github.com/sindresorhus/term-size) | MIT | `term-size@2.2.1` |
| [sindresorhus/text-extensions](https://github.com/sindresorhus/text-extensions) | MIT | `text-extensions@2.4.0` |
| [substack/text-table](https://github.com/substack/text-table) | MIT | `text-table@0.2.0` |
| [thenables/thenify-all](https://github.com/thenables/thenify-all) | MIT | `thenify-all@1.6.0` |
| [thenables/thenify](https://github.com/thenables/thenify) | MIT | `thenify@3.3.1` |
| [rvagg/through2](https://github.com/rvagg/through2) | MIT | `through2@4.0.2` |
| [dominictarr/through](https://github.com/dominictarr/through) | MIT | `through@2.3.8` |
| [tinylibs/tinybench](https://github.com/tinylibs/tinybench) | MIT | `tinybench@2.9.0` |
| [tinylibs/tinyexec](https://github.com/tinylibs/tinyexec) | MIT | `tinyexec@0.3.2` |
| [SuperchupuDev/tinyglobby](https://github.com/SuperchupuDev/tinyglobby) | MIT | `tinyglobby@0.2.15` |
| [tinylibs/tinypool](https://github.com/tinylibs/tinypool) | MIT | `tinypool@0.8.4` |
| [tinylibs/tinyspy](https://github.com/tinylibs/tinyspy) | MIT | `tinyspy@2.2.1` |
| [atomiks/tippyjs](https://github.com/atomiks/tippyjs) | MIT | `tippy.js@6.3.7` |
| [raszi/node-tmp](https://github.com/raszi/node-tmp) | MIT | `tmp@0.0.33` |
| [micromatch/to-regex-range](https://github.com/micromatch/to-regex-range) | MIT | `to-regex-range@5.0.1` |
| [component/toidentifier](https://github.com/component/toidentifier) | MIT | `toidentifier@1.0.1` |
| [Sebmaster/tr46.js](https://github.com/Sebmaster/tr46.js) | MIT | `tr46@1.0.1` |
| [pkrumins/node-tree-kill](https://github.com/pkrumins/node-tree-kill) | MIT | `tree-kill@1.2.2` |
| [sindresorhus/trim-newlines](https://github.com/sindresorhus/trim-newlines) | MIT | `trim-newlines@3.0.1` |
| [JoshuaKGoldberg/ts-api-utils](https://github.com/JoshuaKGoldberg/ts-api-utils) | MIT | `ts-api-utils@1.4.3` |
| [gristlabs/ts-interface-checker](https://github.com/gristlabs/ts-interface-checker) | Apache-2.0 | `ts-interface-checker@0.1.13` |
| [dividab/tsconfig-paths](https://github.com/dividab/tsconfig-paths) | MIT | `tsconfig-paths@3.15.0` |
| [Microsoft/tslib](https://github.com/Microsoft/tslib) | 0BSD | `tslib@2.8.1` |
| [vercel/turbo](https://github.com/vercel/turbo) | MPL-2.0 | `turbo-darwin-64@1.13.4`, `turbo-darwin-arm64@1.13.4`, `turbo-linux-64@1.13.4`, `turbo-linux-arm64@1.13.4`, `turbo-windows-64@1.13.4`, `turbo-windows-arm64@1.13.4` |
| [gkz/type-check](https://github.com/gkz/type-check) | MIT | `type-check@0.4.0` |
| [chaijs/type-detect](https://github.com/chaijs/type-detect) | MIT | `type-detect@4.1.0` |
| [sindresorhus/type-fest](https://github.com/sindresorhus/type-fest) | (MIT OR CC0-1.0) | `type-fest@0.18.1`, `type-fest@0.20.2`, `type-fest@0.21.3`, `type-fest@0.6.0`, `type-fest@0.8.1` |
| [jshttp/type-is](https://github.com/jshttp/type-is) | MIT | `type-is@2.1.0` |
| [inspect-js/typed-array-buffer](https://github.com/inspect-js/typed-array-buffer) | MIT | `typed-array-buffer@1.0.3` |
| [inspect-js/typed-array-byte-length](https://github.com/inspect-js/typed-array-byte-length) | MIT | `typed-array-byte-length@1.0.3` |
| [inspect-js/typed-array-byte-offset](https://github.com/inspect-js/typed-array-byte-offset) | MIT | `typed-array-byte-offset@1.0.4` |
| [inspect-js/typed-array-length](https://github.com/inspect-js/typed-array-length) | MIT | `typed-array-length@1.0.7` |
| [markdown-it/uc.micro](https://github.com/markdown-it/uc.micro) | MIT | `uc.micro@2.1.0` |
| [unjs/ufo](https://github.com/unjs/ufo) | MIT | `ufo@1.6.1` |
| [ljharb/unbox-primitive](https://github.com/ljharb/unbox-primitive) | MIT | `unbox-primitive@1.1.0` |
| [nodejs/undici](https://github.com/nodejs/undici) | MIT | `undici-types@6.21.0` |
| [RyanZim/universalify](https://github.com/RyanZim/universalify) | MIT | `universalify@0.1.2`, `universalify@2.0.1` |
| [stream-utils/unpipe](https://github.com/stream-utils/unpipe) | MIT | `unpipe@1.0.0` |
| [browserslist/update-db](https://github.com/browserslist/update-db) | MIT | `update-browserslist-db@1.1.4` |
| [garycourt/uri-js](https://github.com/garycourt/uri-js) | BSD-2-Clause | `uri-js@4.4.1` |
| [TooTallNate/util-deprecate](https://github.com/TooTallNate/util-deprecate) | MIT | `util-deprecate@1.0.2` |
| [kemitchell/validate-npm-package-license.js](https://github.com/kemitchell/validate-npm-package-license.js) | Apache-2.0 | `validate-npm-package-license@3.0.4` |
| [jshttp/vary](https://github.com/jshttp/vary) | MIT | `vary@1.1.2` |
| [vitejs/vite](https://github.com/vitejs/vite) | MIT | `vite@5.4.21` |
| [marijnh/w3c-keyname](https://github.com/marijnh/w3c-keyname) | MIT | `w3c-keyname@2.2.8` |
| [jsdom/webidl-conversions](https://github.com/jsdom/webidl-conversions) | BSD-2-Clause | `webidl-conversions@4.0.2` |
| [jsdom/whatwg-url](https://github.com/jsdom/whatwg-url) | MIT | `whatwg-url@7.1.0` |
| [inspect-js/which-boxed-primitive](https://github.com/inspect-js/which-boxed-primitive) | MIT | `which-boxed-primitive@1.1.1` |
| [inspect-js/which-builtin-type](https://github.com/inspect-js/which-builtin-type) | MIT | `which-builtin-type@1.2.1` |
| [inspect-js/which-collection](https://github.com/inspect-js/which-collection) | MIT | `which-collection@1.0.2` |
| [inspect-js/which-typed-array](https://github.com/inspect-js/which-typed-array) | MIT | `which-typed-array@1.1.19` |
| [isaacs/node-which](https://github.com/isaacs/node-which) | ISC | `which@2.0.2` |
| [mafintosh/why-is-node-running](https://github.com/mafintosh/why-is-node-running) | MIT | `why-is-node-running@2.3.0` |
| [jonschlinkert/word-wrap](https://github.com/jonschlinkert/word-wrap) | MIT | `word-wrap@1.2.5` |
| [chalk/wrap-ansi](https://github.com/chalk/wrap-ansi) | MIT | `wrap-ansi@6.2.0`, `wrap-ansi@7.0.0`, `wrap-ansi@8.1.0`, `wrap-ansi@9.0.2` |
| [npm/wrappy](https://github.com/npm/wrappy) | ISC | `wrappy@1.0.2` |
| [yargs/y18n](https://github.com/yargs/y18n) | ISC | `y18n@5.0.8` |
| [isaacs/yallist](https://github.com/isaacs/yallist) | ISC | `yallist@4.0.0` |
| [eemeli/yaml](https://github.com/eemeli/yaml) | ISC | `yaml@2.8.1` |
| [yargs/yargs-parser](https://github.com/yargs/yargs-parser) | ISC | `yargs-parser@20.2.9`, `yargs-parser@21.1.1` |
| [yargs/yargs](https://github.com/yargs/yargs) | MIT | `yargs@17.7.2` |
| [sindresorhus/yocto-queue](https://github.com/sindresorhus/yocto-queue) | MIT | `yocto-queue@0.1.0`, `yocto-queue@1.2.1` |
| [StefanTerdell/zod-to-json-schema](https://github.com/StefanTerdell/zod-to-json-schema) | ISC | `zod-to-json-schema@3.25.2` |

<!-- prettier-ignore-end -->
