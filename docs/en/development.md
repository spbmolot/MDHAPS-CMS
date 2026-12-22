# Development and testing

## Project map

| Path                                   | Where to make changes                                                                                    |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `core/api/app`                         | FastAPI. Route registration in `api/routes.py`, business logic in `services`, models and queries in `db` |
| `core/api/alembic/versions`            | Ordered SQLite and PostgreSQL migrations                                                                 |
| `core/admin`                           | Editor UI, Next.js pages, translations and session client                                                |
| `themes/default`, `themes/studio`      | Two public themes with a shared content model                                                            |
| `core/plugin-host`, `examples/plugins` | Extension service and sample JavaScript and Python plugins                                               |
| `packages`                             | SDK, blocks, forms, visual settings, theme tools, plugins and project generators                         |
| `tests`, `core/api/tests`              | End-to-end scenarios, security, load, compatibility and API tests                                        |
| `deploy`, `infra`                      | Installation, updates, recovery, monitoring and proxy configuration                                      |
| `tools`, `docs`                        | Generated references, manual translations, attribution and releases                                      |

## Workstation setup

Use a Git clone for contributions. Install Node.js 24 starting with 24.24.0, pnpm 8.15.0 and Python 3.12. Local sign-in requires Redis. Prepare Docker Compose or configure a separate Redis instance using the [installation guide](installation.md). On Windows open the project using an uppercase drive letter, for example `D:\Projects\MDHAPS-CMS`. Mixing drive-letter case can load duplicate Next.js modules.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
git switch -c feature/editor-preview
node install.js --check
node install.js
pnpm exec husky
```

The installer builds the SDK, creates `.venv` and configures the API. Activate that environment in each terminal running Python. On Linux run the following command.

```bash
source .venv/bin/activate
```

In PowerShell use the Windows activation command.

```powershell
.\.venv\Scripts\Activate.ps1
```

From the root, install the test dependencies, check port availability and start the applications.

```sh
python -m pip install -r core/api/requirements-dev.txt
node start.js --check
node start.js
```

Check the [admin](http://127.0.0.1:3011), [default theme](http://127.0.0.1:3010) or [Studio](http://127.0.0.1:3012) and [editorial readiness](http://127.0.0.1:8020/api/health/editorial). The launcher starts the API and two Next.js applications using webpack. Theme selection follows `config/theme-settings.json`. Restart the process after editing Python code. Use `Ctrl+C` to stop the applications. Redis runs separately. See [search](search.md) and [plugins](plugins.md) for optional services.

## Changing a feature

1. Start with a test reproducing the issue. For API changes cover authorized and unauthorized access, bad input and retries. For the editor consider concurrent saves in two tabs and language switching.
2. Register the FastAPI route with permission checks. In the admin use `apiFetch` from `core/admin/lib/api.ts`. This client sends cookies and refreshes the session. Enqueue synchronization jobs in the same transaction as content changes.
3. For a shared model update the SDK, both themes and examples. Test a direct visit to a missing page and confirm the actual HTTP 404 status. Check long labels, mobile layout, keyboard navigation and Arabic text direction for new UI controls.
4. Update the English and Russian manuals together. Run `pnpm docs:reference` after modifying API routes or settings. For new dependencies check permissions and credits against the [licensing guide](licensing.md). See [localization](localization.md) to add a language.

## Migrations

Use a separate development database. Prepare an empty database at the current revision before changing models. After the model change, run these commands from `core/api`. Replace the example migration title. Review the generated file, data transformations and downgrade before applying it.

```sh
alembic revision --autogenerate -m "add editorial preview"
```

Use `op.batch_alter_table` for column changes. Guard PostgreSQL-only indexes by dialect. Keep upgrade and downgrade functional and repeat verification on each database engine with a separate `DATABASE_URL`. Generate the revision only once.

```sh
alembic upgrade head
alembic check
python -m pytest tests/test_migrations.py -q
```

## Checks before a pull request

Stop the local launcher before building. Concurrent development and build processes writing to `.next` can break the output. Run the following checks from the repository root.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm test:installer
pnpm test:docs
pnpm test:release
pnpm docs:check
pnpm docs:build
python tools/reference.py --check
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
python -m pytest tests/security -q
```

Run the API suite from `core/api`. You can specify a test file path when diagnosing one change.

```sh
python -m ruff check app scripts tests --select E9,F63,F7,F82
python -m pytest -q -rs
```

**Warning.** Tests use a temporary SQLite database by default. Setting `MDHAPS_TEST_DATABASE_URL` allows fixtures to drop and recreate tables in the selected database. Tests with `MEILISEARCH_TEST_URL` clear test indexes. Use a separate instance for `CLICKHOUSE_TEST_HOST` with permission to create and drop test databases. Review skipped integration checks in the test summary.

Browser tests create content and change settings. Prepare a dedicated database, uploads, configuration, Redis, Meilisearch and ClickHouse following the `e2e` job in [CI](../../.github/workflows/ci.yml). Create a test administrator and set `E2E_ADMIN_EMAIL` and `E2E_ADMIN_PASSWORD`. Free the application ports. Local Playwright can reuse running processes. Run the following commands from the root.

```sh
pnpm exec playwright install chromium
pnpm test:e2e
```

## Diagnosing CI and submitting changes

- If dependency installation stops, check the pnpm version and whether `pnpm-lock.yaml` matches the manifests. After intentional dependency changes, update the lockfile with that pnpm version and review the Git diff.
- If the build passes locally but fails in CI, check import path casing and install in a clean clone. Old package builds can mask missing dependencies.
- If a browser test fails, use the file and line in the CI summary. Reproduce locally to inspect the first failing request. Keep Playwright traces, screenshots and session data private. For sign-in failures check Redis and the exact admin origins in API settings.
- Before submitting, inspect `git diff --cached` and `git diff --cached --check`. Exclude secrets, backups, real logs, databases and client uploads. Use Conventional Commits, for example `fix(admin): keep the preview language`. Scope rules live in `.commitlintrc.json`.
- Open a pull request against `master`. Explain the problem, result, checks and rollback steps. Attach screenshots without personal data for UI changes. For published packages include a change description using `pnpm changeset`. See [contribution guidelines](../../CONTRIBUTING.md) and [releases](releases.md).
