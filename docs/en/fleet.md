# Manage client sites

## Separate customer environments

Set `FLEET_DIR` only on the agency API. Use an absolute, access-controlled directory outside the checkout and public uploads. Restart the API. A single agency installation owns the registry. Give each customer a separate database, secrets, uploads, ports, Redis instance and search instance. Search index names can coincide across sites.

1. Open `/sites` as `admin` or `super_admin` with `users:manage` and `settings:manage`. Set the agency name, accent and optional logo under Branding. Customer site design and personal preferences remain independent.
2. Choose the magazine or Studio starter. Give the project a unique code such as `forma-studio`. Check the generated ports in `sites/forma-studio/instance.json` and retrieve initial credentials privately from `private/forma-studio.json` inside the registry. Change the password on first sign-in.
3. Prepare an isolated Redis. The following PowerShell example assumes a prepared local instance on port 6388 and a new site in the stated directory. Wait for the ready message, then check the site from the console.

```powershell
$env:FLEET_DIR = 'D:\MDHAPS-Agency'
$site = Join-Path $env:FLEET_DIR 'sites/forma-studio'
$env:SITE_REDIS_URL = 'redis://127.0.0.1:6388/0'
$py = '.\.venv\Scripts\python.exe'
& $py deploy/installers/fleet_site.py prepare --site $site
& $py deploy/installers/fleet_site.py run --site $site --redis-url $env:SITE_REDIS_URL
```

## Delegate and operate

Create an account under Access. Select the client and save the assignment. The `fleet_client` role shows assigned site summaries. Editing content needs a separate role inside that site. Test by signing in as a restricted client and checking that other sites, backups and operator actions are unavailable.

Use Check all to verify service status, versions, latest backup and operation history. Before updating the CMS, theme or plugins make a site backup and verify the result afterwards. Registering a domain does not establish ownership. For a public launch configure DNS, the production processes and TLS, review the proxy fragment and apply it after each domain change. The local runner is for development. See [server deployment](production.md) and [recovery](recovery.md).

## Updating a group of sites

Set `FLEET_RELEASE_DIR` to a verified release directory. Check the sites and select one to ten in the desired order. The first wave updates one site, the next up to three and the last up to six. Approve each subsequent wave. Sites are updated sequentially. If the release files change or any check fails, the queue stops before the next site.

Each card shows the CMS version, domain, certificate and available operations. Use `data/site.db` for SQLite. For PostgreSQL, assign a separate database and role, set `DATABASE_URL` in `core/api/.env` with the prefix `postgresql+asyncpg://` and install PostgreSQL client tools. If the release changes PostgreSQL migrations, upgrade the schema separately during a maintenance window. Fleet stops before replacing the code.

Before updating each site in a group, Fleet creates a backup and tests a restore. You can run the test separately. It covers the database, media, settings, import mappings, search, sign-in, a test publication and a form submission. Fleet records the last successful check, its duration and the age of the snapshot when the check began. This age estimates the interval of potentially missing data. By default the test uses a separate process with a temporary database. If search is enabled, install `meilisearch` on the test host.

To test on another server, set `FLEET_RECOVERY_RUNNER` to the absolute path of a trusted program. It must securely stream the archive to the first command below on standard input and return only its JSON. The archive contains secrets. Public domains require an independent observer. Set `FLEET_PROBE_RUNNER` to a program that invokes the second command the same way from an external network. Substitute your own domain. The observer checks HTTPS, the home page, API readiness and version. Results expire after 15 minutes.

```bash
python -I deploy/installers/fleet_recovery.py
python -I deploy/installers/fleet_probe.py --allow www.example.org
```

Run the recovery worker as a separate unprivileged user. PostgreSQL restores need server tools on the test host. Keep the standard directories and unique keys for each site. For a domain, place the certificate chain in `tls/fullchain.pem` even with automatic issuance. If a worker exits unexpectedly, inspect the last site manually before starting again.

When a restart is required, build and start the updated site, then resume verification. If submissions changed after backup, save them, compare them with the copy, acknowledge reconciliation on the site card and start a new group. Cancelling keeps completed changes. Fleet never restores an old database automatically.
