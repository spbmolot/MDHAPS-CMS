# Server installation, updates and monitoring

**`2.0.0-rc.1` has not been published. Use an isolated test copy only. Keep the previous code, back up the data and test rollback before upgrading.**

Use the service installers on an isolated server where MDHAPS can own the site, service names, selected ports and proxy configuration. For a workstation use the [local installer](installation.md). Schedule a maintenance window and prepare a [tested backup](recovery.md) before changing an existing installation.

## Before you start

1. Prepare Ubuntu or Debian with `apt-get` and `systemd`, or Windows Server with administrator access. Choose a system with Python `3.12` available. The build needs Node.js `>=24.24.0 <25` and pnpm `8.15.0`. The installers can install system packages, so review them before running as an administrator.
2. Point the domain to this host. Allow traffic on ports `80` and `443`, and check both IPv4 and IPv6 records. Reserve the internal ports for local processes. When a proxy or load balancer already terminates TLS, adapt its origin and forwarding configuration before opening traffic.
3. Prepare a dedicated Redis for browser sessions. Linux installs Redis locally. On Windows the default is an existing server at `127.0.0.1:6379` or `MDHAPS_REDIS_URL`. The optional `MDHAPS_REDIS=1` selects Memurai Developer for development or tests only, as explained in the [vendor FAQ](https://www.memurai.com/faq).
4. Choose SQLite for a small site or prepare an empty PostgreSQL database, its owner and compatible client tools. No server installer provisions a PostgreSQL database for you. Plan space for dependencies, the build, uploaded files, temporary restores and backups.
5. Verify the release checksum and unpack the code into a directory separate from the target. Keep that release available. For a private repository use a trusted checkout and pass its path via `MDHAPS_SOURCE_DIR`. Never put access tokens into a repository URL.

## Linux with nginx and systemd

Run from the source directory. The interactive installer asks for the destination, domain, ports, services, database and administrator credentials. The target defaults to `/var/www/mdhaps`.

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

For unattended installation inject `MDHAPS_ADMIN_PASSWORD` from a protected job variable. Replace the domain and address in the example. The following command requests a Let's Encrypt certificate via Certbot, enables search and keeps ClickHouse off. Use only one installation method per site.

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

Run these checks from the host. If `systemd` is unavailable, the script may have written files without starting services. Treat that state as incomplete.

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server with IIS and NSSM

Open Windows PowerShell as Administrator in the source directory. The installer uses Chocolatey, IIS URL Rewrite and ARR, NSSM and optionally win-acme. Prepare the Redis connection first. The target defaults to `C:\Sites\mdhaps`.

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

For unattended installation inject `MDHAPS_ADMIN_PASSWORD` and `MDHAPS_REDIS_URL` into an isolated provisioning process. Replace the example values before starting. This profile uses an existing Redis. The Windows installer does not install ClickHouse.

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

Inspect service status, the backup task and installer logs.

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## Installer parameters

| Variable                                                                           | Meaning                                                                                                                                         |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | Site name and hostname without scheme or path.                                                                                                  |
| `MDHAPS_THEME` | Set `MDHAPS_THEME=studio` for a new Studio site. The default is `default`. Sample data requires an empty database and configuration directory. Updates keep the selected theme. The installer checks the API theme and compares the running build with its manifest, including version, languages and blocks. |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | Internal ports. Defaults start at `8020`, `3011`, `3010`, `8030`. Use different available ports.                                                |
| `MDHAPS_DB`                                                                        | `sqlite` or `postgresql`. For PostgreSQL also set `MDHAPS_DB_HOST`, `MDHAPS_DB_PORT`, `MDHAPS_DB_NAME`, `MDHAPS_DB_USER`, `MDHAPS_DB_PASSWORD`. |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | `1` to install local Meilisearch, `0` to skip.                                                                                                  |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | Linux only. `1` to install ClickHouse, `0` to skip.                                                                                             |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | Set `1` and a contact address for automatic certificate issuance.                                                                               |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | External archive directory and separate private key file. See [Recovery](recovery.md).                                                          |

On Linux pass additional variables through the provisioning environment or add their names to `sudo --preserve-env`. Pass secrets from a protected job step only. Review the generated `core/api/.env` and file permissions without printing secrets in CI. Keep a copy of settings supplied only by the service environment.

On a new server, `MDHAPS_SEARCH=0` skips local Meilisearch and writes `SEARCH_ENABLED=false` to `core/api/.env`. A new local installation also disables search. Existing sites without this setting keep search enabled. For an external provider set `SEARCH_ENABLED=true` and configure [search](search.md). Restart the API and run `python scripts/reindex_search.py` from `core/api`.

For local development, `node start.js` reads the active theme at startup. With Studio it sets `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` and clears `THEME_REVALIDATE_URL`. Default uses `/api/revalidate` on port `3010`. Set `THEME_PORT` to change the port. Restart the launcher after switching themes.

## Readiness and monitoring

Replace the example origin in these commands. Run the public probe from outside the site network as well. Verify the TLS certificate and a redirect from HTTP before signing in. On a production site admin sign-in requires HTTPS and the exact origin in `ADMIN_ORIGINS`.

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- Check `/api/health/live` for the API process, `/api/health/ready` for public readiness and `/api/health/editorial` for the database and session store. An outage of Redis can block editors while readers still see pages.
- Sign in at `/admin/login`, verify an upload and a translated page. Check the search index if enabled. Confirm that a missing page returns HTTP 404. Approve and synchronize only reviewed [plugins](plugins.md).
- Use `/api/health/operations` for queues and database health. Grant a monitoring key only `operations:read`. Store the monitor configuration outside the site with access limited to the monitoring account. Run `test-alert` to check delivery and `check` on a schedule. The `accept` mode creates and deletes public test content, so use an isolated staging site. Search is checked only when enabled.

Example monitor file for Linux. On Windows replace absolute paths with local paths such as `C:/Sites/mdhaps`. Set up the external backup marker first. Replace all placeholders and use a real alert receiver.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## Update a running server

1. Verify free disk space, tool versions and the last recoverable archive. Record the current commit or release directory. Pause writes and wait for any backup job to finish. Test on a staging copy first. Time migration `032` on a copy of the site. Pause writes during the upgrade and allow disk space for both the backup and the tag index.
2. Extract the new release into a separate directory and run the updater from the installed site. Set `MDHAPS_SOURCE_DIR` to the directory containing the new source tree. The default update creates a `before-update` archive. The scripts may stop services, migrate the database, rebuild the applications and refresh the search index.
3. Repeat readiness checks and a real sign-in. Confirm scheduled backups and monitoring resumed. If the update fails, keep traffic paused and follow [Recovery](recovery.md).

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

For an installation that tracks Git directly, unset `MDHAPS_SOURCE_DIR` and use the same updater with `--ref` on Linux or `-Ref` on Windows followed by a reviewed tag or commit. A local copy uses its saved source path when no new path is supplied. To change the public URL used by the update checks, set `MDHAPS_SITE_URL`.

For a standalone API build the image from the project root. The example below uses Python 3.12. Mount persistent storage for data, configuration, uploads and backups. Pass connection settings and both secret keys through the environment. The Linux service example runs `core/api/start.sh` with `ENVIRONMENT=production`. After restart check `GET /api/health/ready`. Expect HTTP 503 when the database is unavailable.

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```
