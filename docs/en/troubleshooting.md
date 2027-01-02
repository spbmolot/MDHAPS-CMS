# Troubleshooting

Record the installed version or commit, time with time zone, affected address and language, HTTP status, request ID and last successful operation. Remove cookies, tokens, database URLs, personal data and secret values from logs before sharing. Keep the original configuration and a verified archive before making changes.

## Identify the failing layer

Use these commands from a development checkout. For a deployed site replace the local origin with its public HTTPS origin, and compare the public response with a request to the internal API on the server. Substitute the selected port if different.

```bash
node --version
pnpm --version
python3 --version
curl -i http://127.0.0.1:8020/api/health/live
curl -i http://127.0.0.1:8020/api/health/ready
curl -i http://127.0.0.1:8020/api/health/editorial
```

```powershell
node --version
pnpm --version
py -3.12 --version
curl.exe -i http://127.0.0.1:8020/api/health/live
curl.exe -i http://127.0.0.1:8020/api/health/ready
curl.exe -i http://127.0.0.1:8020/api/health/editorial
```

| Observation                                   | First checks                                                                                                        |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| No response from `/api/health/live`           | Check the port, API process, interpreter, installed dependencies and startup log.                                   |
| `/api/health/ready` returns `503`             | Verify the database and credentials, write access to the SQLite data directory or available PostgreSQL connections. |
| `/api/health/editorial` returns `503`         | If database readiness succeeds, check the Redis address, credentials and availability.                              |
| Local probe succeeds but the public URL fails | Check DNS, certificate, proxy routes and service bindings. Review nginx or IIS logs.                                |
| Admin only fails                              | Check `/admin/login` in production, the configured base path, the trusted HTTPS origin, Redis and cookie handling.  |
| Only search fails                             | Check Meilisearch and the index. Its availability is independent of public database readiness.                      |

## Installation and build failures

- Run `node install.js --check` on a clean source directory. If the tool reports an unmanaged `core/api/.env`, preserve it. For an established local setup use `node start.js --check`. A fresh installation needs a separate directory.
- Use Node.js `>=24.24.0 <25`, pnpm `8.15.0` and Python `3.12`. If the Python launcher selects another version, set `MDHAPS_PYTHON` to the correct executable. An existing `.venv` may still reference an older installation. Inspect its interpreter before repairing dependencies.
- If the lockfile check fails, make sure all `package.json` files and `pnpm-lock.yaml` come from the same release. Keep `--frozen-lockfile` enabled. Check free space in the system temporary directory as well as the project and dependency cache volumes.
- If `@mdhaps/sdk` is missing, install the workspace from the root and build the SDK before starting either frontend. When Windows reports `Missing ActionQueueContext`, stop the affected development processes, reopen the repository with an uppercase drive letter, and restart with webpack. For stale chunks, move only the stopped app’s `.next` directory aside before rebuilding.

```sh
pnpm install --frozen-lockfile
pnpm --filter @mdhaps/sdk build
node start.js --check
```

## Port conflicts and Redis

Stop only processes you own, or select three different ports in a dedicated shell. Use the same variables for checking and starting. These examples change only the local launcher. They leave the Redis port unchanged.

```bash
export API_PORT=8040 ADMIN_PORT=3021 THEME_PORT=3020
node start.js --check && node start.js
```

```powershell
$env:API_PORT = '8040'
$env:ADMIN_PORT = '3021'
$env:THEME_PORT = '3020'
node start.js --check
if ($LASTEXITCODE -eq 0) { node start.js }
```

If using the bundled Redis, verify the container and a `PONG` response. For an external instance check the configured `REDIS_URL` with its operator. Preserve other sessions and queue data. Clearing an entire Redis database can affect unrelated sites.

```sh
docker compose ps redis
docker compose up -d --wait redis
docker compose exec -T redis redis-cli ping
```

## Sign-in, publishing and media

- After repeated login failures, stop retrying and wait for the configured lockout to expire. The default limit is five failures per IP and email pair in 15 minutes. Check the original admin address. Repeating installation does not reset an existing password.
- For a `401` after a session change, sign in again. For a `403`, check the account’s [permissions](roles.md), the exact browser origin and the production HTTPS configuration. If only the production UI fails, verify `ADMIN_BASE_PATH=/admin` at build and runtime. Rebuild after changing `NEXT_PUBLIC_API_URL`.
- Only a network interruption while sending a user’s choice triggers a fresh profile read on the site, in Studio and in the admin panel. If the choice was saved or the account changed, nothing is resent. If the old values remain unchanged, the client may retry once conditionally within the original timeout.
- If saving the theme or language fails, check the account and the current value. You can retry manually, including from the admin header. This mechanism never retries `POST` requests for form submissions, analytics or publishing.
- For a stale page, confirm publication and language status first. Compare `THEME_REVALIDATE_URL`, shared `REVALIDATE_SECRET` and the active theme. For Studio without revalidation verify `THEME_RUNTIME_URL`. Review pending jobs in the administration panel before retrying failed operations.
- If an upload returns `404`, compare `UPLOADS_DIR` with the proxy mapping for `/uploads/`. For a legacy layout inspect `python scripts/migrate_uploads.py --dry-run` in the API environment. Review the plan and make a backup before moving any files.
- If a plugin hook blocks saving, check plugin-host logs, the matching `PLUGIN_HOST_SECRET` and the approved version in `plugins/approved.json`. Restart the service after changing plugin code and synchronize the registry in the admin panel.
- To check `SameSite=Strict` on Windows, install the browser matched to the pinned Playwright version with `pnpm exec playwright install webkit`. Then run `node tests/compatibility/browser_cookie_check.mjs webkit` from the project root. A local server checks which cookies arrive after cross-site navigation.
- If the browser cannot read an export, check file access and select it again. On `NotFoundError`, the admin retries the local read once after 80 ms. The file stays on your computer until it has been read and validated as UTF-8. Leaving the page during the read cancels the preview.
- If a Default preview returns `HTTP 500` behind a proxy, check that HTTPS terminates at the proxy and the next hop uses the theme server’s protocol. Rebuild and restart the theme. Redact `preview_token` from logs.
- A draft’s public URL must not cache a `404` response. After unpublishing, previously public text may remain visible until cache invalidation finishes. Check the theme queue in `/api/health/operations`, then open the URL while signed out.

## Inspect services and schema

The following examples use the default service directories. Check the revision and compare it with the release’s migration head. The commands read the current revision. Schedule the [standard update](production.md) and prepare [recovery](recovery.md) before applying a migration. Avoid marking a database as upgraded manually.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python -m alembic current
sudo venv/bin/python -m alembic heads
sudo journalctl -u mdhaps-api -u mdhaps-plugins -n 80 --no-pager
sudo systemctl status mdhaps-backup.timer --no-pager
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\mdhaps-api.log' -Tail 80
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
```

For repeated `503` under load, inspect `/api/health/operations/pool` with `operations:read`. Check waiting connections, timeouts and the database connection budget across processes. For a large catalogue, the first [SEO audit](seo.md) can take minutes. Check its progress before requesting a forced refresh. For search errors inspect [search setup](search.md) before rebuilding any index.
