# Configuration and service boundaries

## Which process reads each value

Put API settings in `core/api/.env` or the service environment. Keep production values outside source archives. After changes restart the affected process. Any variable prefixed with `NEXT_PUBLIC_` is browser-visible and may be embedded at build time. Never use that prefix for a credential. See [the full variable list](routes.md).

| Process       | Settings and checks                                                                                                                                                                                      |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API           | `ENVIRONMENT`, `DEBUG`, `API_HOST`, `API_PORT`. Deploy with production settings and debug disabled. Bind only to the intended interface.                                                                 |
| API sessions  | `SECRET_KEY` and `JWT_SECRET_KEY`. Generate two independent random values of at least 32 characters. Keep the same values across workers. Plan for reauthentication on rotation.                         |
| Data          | `DATABASE_URL`, `REDIS_URL`, `CONFIG_DIR`, `UPLOADS_DIR`, `BACKUPS_DIR`. Use consistent absolute paths in the API, scheduler and maintenance tasks.                                                      |
| Admin build   | `ADMIN_BASE_PATH` is normally `/admin` in production. Set `NEXT_PUBLIC_API_URL` to the public API origin or an empty value for same-origin access. Rebuild after changing either value.                  |
| Theme runtime | `MDHAPS_API_URL` is a server-side URL including `/api` and overrides the build-time URL for SDK server configuration. Match `REVALIDATE_SECRET` on both sides and set `THEME_REVALIDATE_URL` in the API. |

## Local connection examples

The following example assumes the API runs from `core/api` and the repository Redis is mapped to port 6381. Use the local installer for first-time setup. Preserve existing secret values on an upgrade.

```dotenv
DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db
REDIS_URL=redis://127.0.0.1:6381/0
CORS_ORIGINS=["http://127.0.0.1:3010","http://127.0.0.1:3011"]
ADMIN_ORIGINS=["http://127.0.0.1:3011"]
APPEARANCE_ORIGINS=["http://127.0.0.1:3010"]
THEME_REVALIDATE_URL=http://127.0.0.1:3010/api/revalidate
```

For PostgreSQL use the `postgresql+asyncpg` scheme and encode credentials in URLs. Reserve connections for maintenance. The upper bound for the API pool is the number of processes multiplied by `DB_POOL_SIZE` plus `DB_POOL_MAX_OVERFLOW` per process. Monitor `GET /api/health/operations/pool` before increasing limits.

## Optional Grafana monitoring

Before running the separate monitoring stack, supply `GF_SECURITY_ADMIN_PASSWORD` to Docker Compose through the environment or an untracked environment file. Use a unique password. Grafana uses it when initializing a new database. For an existing installation, change the password in Grafana.

```sh
docker compose -f infra/docker/docker-compose.observability.yml up -d
docker compose -f infra/docker/docker-compose.observability.yml ps
```

The stack publishes its ports on `127.0.0.1`. Open Grafana on the host using the port reported by Compose.

## Validate the deployment

1. Set `ALLOWED_HOSTS` to actual host names and list trusted browser origins with scheme and port. Use a consistent host for cookies. Configure proxy forwarding only from the trusted proxy. Keep the database, Redis, search and plugin host off the public network.
2. Check `GET /api/health/live` and `GET /api/health/editorial`. Sign in, refresh a page, save a draft and open a preview. Disconnecting Redis affects refresh, revocation and throttling. Check dependency health before admitting users.
3. Enable optional [search](search.md), [analytics](analytics.md), [forms](forms.md) and [plugins](plugins.md) one service at a time. Verify a real test operation and inspect logs before enabling the next service.
