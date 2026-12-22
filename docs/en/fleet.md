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
