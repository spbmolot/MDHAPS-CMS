# Release checks and on-call operations

Run `deploy/operations/monitor.py` with Python 3.11+ and `httpx` from the API environment. Check the public HTTPS address from a separate machine outside the site network. Every mode verifies the certificate and hostname. For an internal certificate authority specify `--ca-file /path/to/ca.pem`. This file must also cover the alert receiver. The explicit `--allow-loopback-http` option is for local tests on `127.0.0.1`, `::1` or `localhost`.

## PostgreSQL connection pool

`GET /api/health/operations` includes `database_pool`. Request `GET /api/health/operations/pool` with `operations:read` for that section alone, without network probes for search or cache. SQLite returns `null`. Poll processes directly or group results by instance and PID. Probes also use the database for authorization. If the pool is exhausted, check the HTTP 503 count and the `Database pool timeout` log entries too.

- `size` is the normal connection count. `in_use` and `peak_in_use` include extra connections. `waiting` shows how many clients are waiting now. `timeouts` accumulates timeout failures.
- `acquire` measures the whole attempt to obtain a connection, including opening it and checking database availability. `wait` measures only blocking waits when the pool is full, including cancellations and timeouts. Each section contains `total_ms`, `max_ms` and individual bucket counts in `counts`. The upper limits in `bounds_ms` are inclusive. The final bucket counts values above the last limit.
- Counters belong to a process. Subtract two snapshots of the same process, then sum matching buckets across processes. Percentiles calculated this way are upper bounds. Start a new series after a restart. See [aggregation tests for the load environment](../../tests/load/test_metrics.py).

The connection budget is `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)`. Defaults are 10 + 20 per process. Leave PostgreSQL capacity for migrations, backup, monitoring and running two releases during a transition. When `DB_POOL_TIMEOUT_SECONDS` elapses (default 30 seconds) the API returns 503 with `Retry-After: 1`. Check the current record version before retrying a write.

## Acceptance checks

Run from the release root. A successful JSON response has `status` set to `ok`. Within `checks`, `null` indicates success. Any failure produces a nonzero exit code.

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- `public` checks the home page, access via `/admin`, the `/admin/login` form, local scripts and stylesheets of both Next.js builds, HTTP status and dependencies at `/api/health/ready` and `/api/health/editorial`. All requests use GET. Also verify JavaScript execution in a browser with Playwright.
- After a successful `public` check, `accept` signs in with a cookie session, verifies the user before and after session refresh, publishes a unique `post`, reads it anonymously through the API and `/blog/{slug}` and waits for the exact slug in search. It deletes the record, verifies HTTP 404 through the API and signs out. `MDHAPS_MONITOR_SEARCH_TIMEOUT` sets the search timeout in seconds, default 30. Use an isolated environment with the default theme and test webhook receivers. Publication is visible to readers, triggers plugins and leaves audit entries. Supply a dedicated editor’s `MDHAPS_MONITOR_EMAIL` and `MDHAPS_MONITOR_PASSWORD` as process secrets for this run only. If you see `verify cleanup of probe-…`, check the specified slug manually.
- Run `peak` separately in an approved test environment. Use the expected total rate and p95 budget for the site. The command alternates GET requests to the home page, sign-in form, `/api/content/post?limit=1` and `/api/health/live`. Ranges are 1–100 requests per second, 1–20 concurrent requests and 1–120 seconds. The report includes actual throughput and p50, p95 and p99 in milliseconds. A missed slot due to a busy client, an empty response, any HTTP status other than 200, a network error or a p95 over budget fails the check. The example is a control run. Size a deployment using actual traffic data and a sustained test.

## Routine monitoring

The on-call engineer named in `MDHAPS_MONITOR_OWNER` handles the first response. Configure the HTTPS receiver with a working on-call channel before enabling alerts. The engineer confirms delivery, informs editors about publication limits and escalates to the service owner. Agree on escalation times and track missed checks independently of the site.

Keep configuration outside the repository and release directories, readable only by the monitoring account. An example for `/etc/mdhaps/monitor.json` follows. On Windows use absolute paths with forward slashes, such as `D:/Sites/mdhaps/config/.last-offsite-backup.json`. Environment variables override JSON fields of the same name. Arguments `--url`, `--ca-file` and `--config` take precedence.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/incoming/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-with-operations-read-key",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

Issue a key with only `operations:read`. The monitor sends it in `X-API-Key` only for `GET /api/health/operations`. Routine checks need neither the editor password nor access to backup contents. `DISK` and `BACKUP_MARKER` refer to the monitoring machine’s filesystem. Run `check` on the site server or mount the data volume and marker file read-only. Run `public` on an independent external host and alert on its exit code. A local check can miss external routing problems.

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

`test-alert` sends two **real** POST requests to the configured receiver with `test: true` and the states `firing` and `resolved`. Confirm the engineer sees both the incident opening and its resolution. To test without external delivery, run `python -m pytest tests/test_operations_monitor.py` from `core/api`. This uses a local HTTPS receiver with a temporary certificate and covers delivery failure and retry.

Schedule `check --config /etc/mdhaps/monitor.json` every minute without overlapping runs. Use a separate state file per site. On initial failure and recovery the receiver gets JSON with `site`, `owner`, `check`, `status`, `detail`, `runbook`, `timestamp` and `test`. HTTP 2xx acknowledges delivery. Accepted transitions are recorded atomically. If the receiver fails to respond and the condition persists, the next check retries delivery. Losing access to operational metrics leaves existing incidents for those metrics open.

## Configure a scheduler

An operator can enable scheduling on a trusted machine. Both examples run only `check`, read a private configuration file with `--config-only` and ignore environment overrides. Supply actual paths to the interpreter, script and configuration. Never put passwords or keys in task descriptions, unit files or command lines. Fill in a **copy** of the [sample JSON](../../deploy/operations/monitor.example.json). Verify `test-alert` and `check` before enabling the schedule.

### Linux

Create a dedicated system account and matching group `mdhaps-monitor` without interactive sign-in. Set the owner of `/etc/mdhaps/monitor.json` to `root:mdhaps-monitor` and permissions to `0640`. Allow directory traversal for the group. Verify the service can read the offsite backup marker and run Python from the virtual environment. systemd creates a private state directory at `/var/lib/mdhaps-monitor`. Run these commands from the installation root on the chosen host.

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

The timer starts 30 seconds after boot and then one minute after the previous check finishes. To stop scheduling run `sudo systemctl disable --now mdhaps-monitor.timer`.

### Windows

The [mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) template assumes installation in `C:\Sites\mdhaps`. Create `C:\ProgramData\MDHAPS\monitor.json` and set `DISK` and `BACKUP_MARKER` for your site, with `STATE` in a separate directory such as `C:/ProgramData/MDHAPS/state/incidents.json`. Limit the configuration ACL to administrators and `LOCAL SERVICE` (SID `S-1-5-19`, read). Grant the service read access to the marker and modify access only to the state directory. Verify paths before running the commands from an elevated PowerShell.

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

The task runs every minute and skips a run if the previous check is still active. See `LastTaskResult` for the latest exit code. Stop scheduling with `Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'`.

## Incident response

The table shows suffixes of `MDHAPS_MONITOR_*` variables. Set thresholds to positive integers.

| Check                                                                                | Default condition and on-call action                                                                                                                                                                                                                   |
| --------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                                                                   | Verify DNS and the certificate externally. Check the proxy, theme service and availability of the current release’s `/_next/static/` assets.                                                                                                                              |
| `admin`                                                                 | Check routing to `/admin`, the sign-in form and `/admin/_next/static/`. Rebuild the admin with `ADMIN_BASE_PATH=/admin` if asset URLs point to the root.                                                                                            |
| `api`                                                                     | Check the API, PostgreSQL and applied migration. After a failed update keep traffic paused and follow the [rollback plan](recovery.md).                                                                                                        |
| `editorial`, `redis`                                | Check API access to Redis and the database. Restore the session store and repeat the editorial check. Check public access separately.                                                                                                               |
| `operations`                                                       | Check the API, key permissions and permissions of its issuer. For 401/403 check key expiry and revocation.                                                                                                                                    |
| `scheduler`                                                         | Publication or removal lag reached `SCHEDULER_LAG` (120 seconds). Check the clock, scheduler database connection and logs. Verify the state of overdue records.                                                                            |
| `search`, `theme`, `meilisearch` | Search is unavailable, a queue reached `QUEUE_LIMIT` (100 jobs) or its oldest job has waited for `QUEUE_AGE` (300 seconds). Check Meilisearch, the revalidation route and API logs, then [inspect the queue and retry jobs](troubleshooting.md).                               |
| `webhooks`                                                           | There were final failures in the last hour or `WEBHOOK_LIMIT` (100 deliveries including retries) are pending. Inspect receiver responses in delivery history and restore the handler. Coordinate retries with the receiver to prevent duplicate execution.            |
| `disk`                                                                   | Less than `DISK_MIN_PERCENT` (10%) of the volume is free. Check file growth and rotation, expand the volume and keep a verified backup before cleanup.                                                                                                                  |
| `backup`                                                               | The verified offsite backup marker is missing, damaged, dated in the future or at least `BACKUP_MAX_HOURS` (30 hours) old. Check backup logs, time and storage availability, then [repeat export and test recovery](recovery.md). |
| `test`, `alerts`                                                           | Confirm both test deliveries. On failure check TLS, the receiver address, permission to write state and alert channel availability.                                                                                                                   |
