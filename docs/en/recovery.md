# Backup, restore and rollback

A site backup contains the database, uploads including WebP variants, configuration, local plugins with `approved.json` and a copy of `core/api/.env` named `api.env` when present. Keep it private. Save the source release or exact Git commit, service settings, certificates and any secrets supplied outside the file separately. Plan separate recovery of Redis, ClickHouse and external storage. The search index is rebuilt from content.

## Create and verify an archive

Run as the backup operator. The commands use the service installers’ default locations. For a development checkout run from `core/api` with the root `.venv` interpreter. For a consistent migration snapshot, pause writes, including the API, background jobs and plugin host. A live scheduled backup may capture files and database rows at slightly different times.

Replace the example archive path with the exact name from the creation log. `verify` reads the archive without replacing site data. `--match-release` requires matching API and migration files. Use `--expected-revision` with the revision recorded for this specific archive if needed.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python scripts/backup.py create --label manual --keep 14
sudo venv/bin/python scripts/backup.py list
ARCHIVE=/var/www/mdhaps/backups/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz
sudo venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py create --label manual --keep 14
if ($LASTEXITCODE) { throw 'Backup failed' }
& $py scripts\backup.py list
$archive = 'C:\Sites\mdhaps\backups\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
```

- `--keep` applies separately to each label. The nightly task keeps 14 unlabelled archives. Updates retain 10 `before-update` copies. `--keep 0` disables pruning for that command. Watch the space used by `pre-restore` copies and release snapshots.
- Check `mdhaps-backup.timer` on Linux and the `MDHAPS backup` scheduled task on Windows. Review the last execution and available disk space. A schedule alone does not establish that a backup succeeded.
- For a custom plugin location, specify `--plugins-dir` before the subcommand and use it consistently in the schedule, creation and recovery commands. Legacy format 1 leaves local plugin files unchanged. Keep a separate copy of those files.

## External storage

1. Mount a separate destination for this site. Confirm that the backup service can access the intended volume. Only then create the empty marker `.mdhaps-offsite` in the mounted directory. The marker helps detect an absent mount.
2. Prepare a private key directory outside the installation, the data folders and both backup locations. Run `keygen` once. Keep an independent protected copy of the key and retain old keys while corresponding archives are needed.
3. Add both absolute paths to `core/api/.env`. On Windows choose a path accessible to the scheduled task, including a UNC path if necessary. Empty values for both settings keep backups local. A missing key, incomplete configuration or missing marker fails the backup.

```bash
cd /var/www/mdhaps/core/api
sudo touch /mnt/remote/mdhaps-site/.mdhaps-offsite
sudo venv/bin/python scripts/backup.py keygen /etc/mdhaps/keys/site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=/mnt/remote/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
New-Item -ItemType File -Path 'X:\mdhaps-site\.mdhaps-offsite'
.\venv\Scripts\python.exe scripts\backup.py keygen C:\Ops\keys\site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=X:/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=C:/Ops/keys/site.key
```

Repeat creation. Confirm the encrypted `.tar.gz.enc` file on external storage and inspect `config/.last-offsite-backup.json`. The local `.tar.gz` remains sensitive. Check restoration from the external copy with the separately stored key. A local mount point alone cannot confirm that another machine holds a copy.

## Restore to a separate target

1. Use trusted source code matching the archive, a prepared Python environment, empty data directories and the same database engine. Keep the original site and database intact. For PostgreSQL prepare a separate empty database with `pg_dump`, `pg_restore` and `psql` available. Do not run `init_db.py` before restoring. Allow temporary space for the extracted archive and copies of data folders.
2. Keep the recovery target offline. Stop the API and plugin host, disable scheduled writes, outbound notifications and integrations. Configure a different Redis and search instance for the test. Never attach the test installation to a live database.
3. Verify the archive on the target. For encrypted archives supply the matching key via `MDHAPS_BACKUP_KEY_FILE`. If the archived settings are needed, use `verify --extract-env` with a new private file outside the site. Review and adapt credentials, paths and URLs before writing the target `core/api/.env`. The restore command preserves this file.
4. The following commands replace the target database and managed data folders. Verify the paths and archive first. Keep the automatic safety backup enabled. If a PostgreSQL schema differs from the archived revision, restore to an empty database. If an archive is from another release, prepare matching source code first.

```bash
cd /srv/recovered/core/api
ARCHIVE=/mnt/remote/mdhaps-site/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc
export MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release && \
  venv/bin/python scripts/backup.py restore "$ARCHIVE" --match-release --yes
```

```powershell
Set-Location C:\Recovered\core\api
$py = '.\venv\Scripts\python.exe'
$archive = 'X:\mdhaps-site\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc'
$env:MDHAPS_BACKUP_KEY_FILE = 'C:\Ops\keys\site.key'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --match-release --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
```

## Roll back an unsuccessful update

Keep traffic paused. Stop all writers and wait for backup tasks to finish. On the affected server use the verified `before-update` archive and previous source snapshot identified in the update log. The examples below assume a local source installation, an explicit reviewed archive, correct destination settings and an additional verified backup. For PostgreSQL choose a separate empty database before restoring across schema versions. The current code may differ from the previous release, so verify against matching code separately before the in-place operation.

```bash
set -e
cd /var/www/mdhaps/core/api
sudo systemctl stop mdhaps-admin mdhaps-theme mdhaps-api mdhaps-plugins
name=mdhaps-YYYYMMDD-HHMMSS-fff-before-update
archive="/var/www/mdhaps/backups/$name.tar.gz"
source_dir="/var/www/mdhaps/backups/source-$name"
sudo test -f "$source_dir/package.json"
sudo venv/bin/python scripts/backup.py verify "$archive"
sudo venv/bin/python scripts/backup.py restore "$archive" --yes
sudo MDHAPS_SOURCE_DIR="$source_dir" bash /var/www/mdhaps/deploy/installers/update.sh --no-backup
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
Stop-Service -Name mdhaps-admin,mdhaps-theme,mdhaps-api,mdhaps-plugins -ErrorAction Stop
$name = 'mdhaps-YYYYMMDD-HHMMSS-fff-before-update'
$archive = "C:\Sites\mdhaps\backups\$name.tar.gz"
$env:MDHAPS_SOURCE_DIR = "C:\Sites\mdhaps\backups\source-$name"
if (!(Test-Path "$env:MDHAPS_SOURCE_DIR\package.json")) { throw 'Release missing' }
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py verify $archive
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
& 'C:\Sites\mdhaps\deploy\installers\update.ps1' -NoBackup
```

A Git installation uses a previous commit instead of a release directory. Do not run the source-directory checks above in that case. After restoring the matching data, unset `MDHAPS_SOURCE_DIR` and run the installed updater with `--ref COMMIT --no-backup` or `-Ref COMMIT -NoBackup`. Replace `COMMIT` with the recorded identifier. These flags skip the updater’s backup, so only use them with a verified recovery copy.

## Confirm recovery

Check service access to data directories and protect configuration secrets. Review [server readiness](production.md), administrator sign-in, translated publications, media URLs, plugin approvals, search and the next backup. If search is enabled and was not rebuilt by the updater, run `python scripts/reindex_search.py` from `core/api` with the target environment. Compare data with the last known publication. Record the snapshot time and time to restore before resuming traffic.

## Checking original files

On creation, verification and restore, the system compares original files with media records in the SQLite or PostgreSQL snapshot. It checks existence, size and the `SHA-256` digest when recorded. A mismatch rejects the new backup before rotation. Pause writes, back up again and test restoration separately.

For the first SQLite restore, the default plugins folder can contain the unchanged `plugins/README.md` and empty `.gitkeep` files. If other data exists, choose empty destination directories and preserve the originals.
