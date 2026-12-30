# Installing and updating MDHAPS

**`2.0.0-rc.1` has not been published. Use an isolated test copy only. Keep the previous code, back up the data and test rollback before upgrading.**

Use the local launcher on a workstation for development. It binds to the loopback interface and runs Next.js in development mode. For a public site use the Linux or Windows Server installer on a dedicated server. These scripts install packages, change service and proxy settings, and may issue a certificate.

## Choose the source

Verify the local archive checksum and extract it into a new directory. Start in its parent directory. Check that `package.json` reports `2.0.0-rc.1`.

When upgrading from 1.9.1 or `2.0.0-beta.2`, migrate the database from `031` to `032`. Time migration `032` on a copy of the site. Pause writes during the upgrade and allow disk space for both the backup and the tag index.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
```

## Local prerequisites

- Node.js `>=24.24.0 <25`, pnpm `8.15.0`, Python `3.12` with `venv` and `pip`.
- Docker with Compose v2 supporting `up --wait`, or an existing Redis instance. Set `MDHAPS_REDIS_URL` before checking if using a separate instance. Redis is required for admin sessions.
- Network access to dependency registries and a writable working directory. On Windows start from an uppercase drive letter such as `D:\Projects\MDHAPS-CMS`.
- SQLite is included. A PostgreSQL connection requires an existing database and a user allowed to create and migrate its schema.

If necessary, install the pinned pnpm version. This global npm command changes the machine's package manager. `MDHAPS_PYTHON` can point to the Python executable when automatic detection selects the wrong interpreter.

```sh
npm install -g pnpm@8.15.0
node install.js --check
```

The preflight reads the source tree and checks tool versions. It does not install packages, create a database, start containers or connect to external databases. Verify that the Docker daemon is running before the actual installation.

## First local run

```sh
node install.js
node start.js --check
node start.js
```

Enter an administrator email and a unique password when prompted. Use at least 8 characters and at most 72 UTF-8 bytes. The installer asks for confirmation and hides interactive password input.

1. Installation creates `.venv`, installs dependencies from `core/api/requirements.txt` and `pnpm-lock.yaml`, and builds the SDK.
2. Unless an external Redis URL is set, Compose starts only Redis on `127.0.0.1:6381`. Installation creates `core/api/.env` with random application, session and revalidation secrets. Keep this file private.
3. The installer checks Redis and runs the same migrations, roles and administrator creation as `core/api/app/db/init_db.py`. The default local database is `data/mdhaps.db`.
4. `node start.js --check` checks the installed files, free ports, API settings and Redis. Starting the launcher waits for `/api/health/editorial` before starting the two frontends. The first page request may take longer while Next.js compiles it.

| Component | Default URL                                              | Port override |
| --------- | -------------------------------------------------------- | ------------- |
| Site      | [http://127.0.0.1:3010](http://127.0.0.1:3010)           | `THEME_PORT`  |
| Admin     | [http://127.0.0.1:3011](http://127.0.0.1:3011)           | `ADMIN_PORT`  |
| API       | [http://127.0.0.1:8020/docs](http://127.0.0.1:8020/docs) | `API_PORT`    |

Always use the same hostname for the admin and API. The launcher reads the active theme from `config/theme-settings.json` at startup. The default theme uses port `3010` and Studio uses `3012`. Use `Ctrl+C` to stop the launcher. Compose services continue to run. To stop only the bundled Redis after the API exits, use `docker compose stop redis`. To start it again, run `docker compose up -d --wait redis`.

## Install Studio with sample content

Choose Studio before the first installation on a new site. Start with an empty database and no existing configuration. The installer creates six entries and 54 translations. Open [Studio](http://127.0.0.1:3012/services/house?lang=ar) and check the right-to-left layout. Reinstalling preserves edits. Skip this option for a standard site.

```sh
node install.js --check --theme studio
node install.js --theme studio
node start.js --check
node start.js
```

## Local automation

Supply `MDHAPS_ADMIN_EMAIL` and `MDHAPS_ADMIN_PASSWORD` from the environment of the installation step. Keep the password out of shell history, logs and repository files. In an interactive terminal, a hidden prompt can provide it just for this step. In CI inject both values from your secret store and run `node install.js --yes` directly. A missing credential causes an error before dependencies are installed.

```bash
(
  export MDHAPS_ADMIN_EMAIL=admin@example.com
  read -rsp 'Administrator password: ' MDHAPS_ADMIN_PASSWORD
  export MDHAPS_ADMIN_PASSWORD
  node install.js --yes
)
```

```powershell
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.com'
$secret = Read-Host 'Administrator password' -AsSecureString
try {
    $env:MDHAPS_ADMIN_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    node install.js --yes
    if ($LASTEXITCODE) { throw 'Installation failed' }
} finally {
    Remove-Item Env:\MDHAPS_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

| Optional setting      | Example                                                    | What it changes                                                                |
| --------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `MDHAPS_DATABASE_URL` | `postgresql+asyncpg://user:password@127.0.0.1:5432/mdhaps` | PostgreSQL for local installation. Percent-encode credentials in the URL.      |
| `MDHAPS_REDIS_URL`    | `redis://127.0.0.1:6379/2`                                 | Use this Redis and skip Docker. An existing instance may also use `rediss://`. |
| `MDHAPS_PYTHON`       | `C:\Python312\python.exe`                                  | Interpreter used to create the virtual environment.                            |

Repeat the installation with the same administrator email to repair dependencies or migrate a local development copy after updating the sources. The existing password and generated secrets are preserved. The installer refuses a manually created `core/api/.env`, an unclaimed SQLite database or a different connection URL for a managed installation. Use an empty directory for a new site. Save data and credentials separately before changing versions.

## Where to go next

Sign in at the admin URL and follow [Create your first site](first-site.md). To add optional services, see [Search](search.md), [Analytics](analytics.md) and [Plugins](plugins.md). See [Server deployment](production.md) for automatic server installation and updates, [Backups and recovery](recovery.md) for data protection, and [Troubleshooting](troubleshooting.md) if a check fails.
