# Source and manual releases

**`2.0.0-rc.1` is a release candidate. Use an isolated test copy only. Keep the previous code, back up the data and test rollback before upgrading.**

## Moving to the release candidate

The `maintenance/1.9` branch provides `1.9.1` with backup file verification and database revision `031`. Keep its code with the site backup. Upgrades from `2.0.0-beta.3` stay at revision `032`. Restore matching code and data together when rolling back.

Upgrading from `2.0.0-beta.2` to `2.0.0-rc.1` requires migration `031` → `032`. Update the API, workers and admin together. Check the [backup](recovery.md), [queue](content.md), [translations](translations.md) and [launch readiness](seo.md) before continuing.

Migration `032` indexes tags on existing entries and published translations. The site uses this index to filter by tag and find related articles. Each tag edit updates the index in the same transaction. Time migration `032` on a copy of the site. Pause writes during the upgrade and allow disk space for both the backup and the tag index.

## What to download

Download the files for `2.0.0-rc.1` from the [release page](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v2.0.0-rc.1). Verify the checksums before unpacking.

| File                           | Purpose                                                                         |
| ------------------------------ | ------------------------------------------------------------------------------- |
| `mdhaps-2.0.0-rc.1.tar.gz`          | Linux sources with installers and configuration examples                        |
| `mdhaps-2.0.0-rc.1.zip`             | The same files in ZIP format for Windows                                        |
| `manifest.json`                | Git revision, tool versions, paths, sizes, permissions and SHA-256 of each file |
| `SHA256SUMS`                   | Checksums for both source archives and the manifest                             |
| `mdhaps-2.0.0-rc.1-docs.zip`        | Offline manual in ten languages                                                 |
| `mdhaps-2.0.0-rc.1-docs.zip.sha256` | Manual checksum                                                                 |

Use the project-named assets. GitHub’s automatic Source code archives may differ in content and checksums. Installation downloads dependencies over the network. To read the manual offline, extract the entire manual archive and open `index.html` in the resulting folder.

## Verify a download

Download your platform archive and `SHA256SUMS` into one folder. Confirm the repository, tag and checksum source before running the installer. A checksum detects corruption but cannot establish the publisher’s identity on its own. Stop on any mismatch and download matching files from the same release again.

On Linux, run these commands in the download folder. To check all three files together, download both archives and the manifest and run `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-2.0.0-rc.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-2.0.0-rc.1.tar.gz
```

On Windows, use PowerShell. Choose an unused extraction path.

```powershell
$archive = "mdhaps-2.0.0-rc.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

After verification, open `mdhaps-2.0.0-rc.1` and follow the [installation guide](installation.md). Keep the manifest and archive so you can restore this exact program version during a rollback.

## Local builds for maintainers

Use a clean clone of the release branch. Check versions in `.node-version` and `package.json`, activate a Python 3.12 environment and install dependencies. If Linux only provides `python3`, use it in place of `python`.

```sh
git status --short
pnpm install --frozen-lockfile
python -m pip install -r core/api/requirements-dev.txt
python tools/reference.py --check
python tools/credits/generate.py --check
pnpm docs:check
pnpm test:release
pnpm lint
pnpm type-check
pnpm test
pnpm build
```

The site version in `package.json`, the project version in `core/api/pyproject.toml` and `__version__` in `core/api/app/__init__.py` must match. Commit changes before packaging. The builder reads `HEAD`, including Git’s original line endings, to make source packages reproducible. Local edits, staged changes and untracked files stay out of the source archives. The HTML generator reads the working tree.

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

Find sources in `dist/release` and the offline manual in `dist/manual`. Use empty output folders for a new build. You can choose a different source output directory. This example also checks that the requested tag matches the version number.

```sh
python tools/release/source.py build --tag v2.0.0-rc.1 --output dist/candidate
python tools/release/source.py verify --tag v2.0.0-rc.1 --output dist/candidate
```

The builder checks paths, file types, modes and contents in both archives against Git. It rejects links, case collisions, local environment files and common runtime data in source directories. Review the changes by hand before pushing. A path filter cannot detect a secret embedded in source code. Also review [licensing and attribution](licensing.md).

## Checks and drafts on GitHub

Use isolated copies to assess the candidate. Stable 2.0 requires permission from each owner and 30 days of observation per project. Check enquiries and CRM on a services site, review and publishing at a publication, and import and search in a catalogue. Resolve critical issues, data loss and unexplained discrepancies before release. The 1.x support period is still open.

1. [CI](../../.github/workflows/ci.yml) tests SQLite and the [rollback check](../../.github/workflows/profile.yml) tests PostgreSQL through nginx. Both start with the code from `v1.0.0`, upgrade the schema from `026` to `032` and verify that the previous version and its data can be restored. To repeat the SQLite test locally, run `python deploy/installers/recovery_drill.py --require-node-build` in a Git clone with the release tag.
2. Test a candidate by manually running [Source distribution](../../.github/workflows/distribution.yml) in Actions. Linux and Windows build and verify both archives, extract the native format, check installer prerequisites and install dependencies from the lockfile.
3. Locate `mdhaps-source-Linux`, `mdhaps-source-Windows` and `mdhaps-offline-manual` in CI results. Artifact retention is set to 14 days. A manual run finishes without creating a release.
4. Only after deciding to release, push a new tag such as `v2.0.0-rc.1` for the verified commit. Protect `v*` tags with repository rules. Tag creation runs CI and the upgrade and rollback test again. On success a separate job with `contents: write` checks the manifests, checksums and tagged commit. It attaches files from one source build and the separate manual build to an [unpublished draft](https://cli.github.com/manual/gh_release_create).
5. Open the draft, review the attachments and add migration and rollback instructions to the release notes. If the upload was interrupted, inspect any partial draft first. A maintainer publishes the release. [Publishing packages to npm](../../.github/workflows/release.yml) and [updating servers](../../.github/workflows/deploy.yml) are separate operations.

Both checks cover `1.2.0` → `1.3.0` without a schema change and upgrades from `1.3.0` and `1.3.1` to the current version. The command below tests the last upgrade and rollback. Compare records, files and import mappings.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## Read-only compatibility forecast

From the candidate’s `core/api` directory set `DATABASE_URL` for a test copy, `CONFIG_DIR` and `THEMES_DIR`. For enabled plugins point `PLUGINS_DIR` at a copy of their files. SQLite requires an offline database with no nonempty journal or WAL. PostgreSQL uses one read-only transaction. Both commands print JSON and do not contact external services.

```sh
python -B -m scripts.upgrade_preflight --target 2.0.0-rc.1
python -B -m scripts.upgrade_preflight --target 2.0.0
```

The first command checks requirements for 2.0.0-rc.1. The second forecasts 2.0.0 using known schemas, page blocks, themes, plugins, integrations and queues. The API version defaults to the target. Override versions with `--target-api`, `--target-sdk` and `--target-plugin-api`. In the 1.9.0 test installation the active Default theme accepts 1.9 and returns `theme_incompatible` for 2.0 because of the `<2.0.0` limit. Use a tested theme version. Editing the limit alone does not establish compatibility.

Exit code 0 means no known blockers, 1 a check error and 2 blockers or missing evidence. Resolve `blockers`, collect evidence for `unknowns` and review `warnings` and `not_checked`. Record approved exceptions separately with the reason, owner and review date. Exceptions do not clear a failure. Rerun after corrections.

## Upgrade and rollback rehearsal

From the root of a trusted clone with tag `v1.3.1`, prepare Python 3.12 with the API dependencies, Docker for Redis and PostgreSQL utilities on `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`). Use an unprivileged account on Linux. The example uses a saved 1.9.1 source tree in `../mdhaps-1.9.1` without assuming a published tag. Choose a fresh report name.

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.9.1 --candidate . --direct --require-2 --engine both --redis-docker --report upgrade-matrix.json
```

On both SQLite and PostgreSQL test three routes including restoration from backup. Upgrade from 1.3.1 to 2.0.0-rc.1 directly or via the saved 1.9.1 snapshot. The third route starts at 1.9.1. Repeat `--via` for any extra intermediate versions in ascending order before the final 1.x.

Each step checks the database revision, record, translation, blocks, media file, form and leads. It tests a new publication and lead. For [rollback](recovery.md) the original archive is restored to a separate empty database with the previous code. The snapshot data must survive and later test records must disappear. On a live site pause writes in advance or agree how to transfer changes made after the backup.

Compare `preflight_before` and `preflight_after`. Remaining blockers or unknowns fail the check. With `--require-2`, `two_ready` confirms all six scenarios passed. A GitHub release needs a published tag for the last 1.x, at least 1.9.1. A local snapshot works for rehearsal. For this candidate, GitHub checks the source at tag `v1.9.1`. A prerelease draft uses `--draft --prerelease`.

**Results for version 1.9.0.** All six upgrade and rollback runs passed on Windows with SQLite 3.49.1 and PostgreSQL 17.6. On 1.3.1, `schema_upgrade_required` flagged revision 028. After migration to 031 all six checks returned `no_blockers_found`. Restoring the snapshots preserved every checked record and lead.

## Clean installation and reboot

[Scale and upgrade checks](../../.github/workflows/scale.yml) and [installation checks](../../.github/workflows/installation-rehearsal.yml) run before draft creation. The latter covers fresh directories, process restart, upgrade, restore and Studio on Linux and Windows. Local runs need the workflow dependencies, including Chromium. On hosted Windows runners `--tcp-fixture` enables a Redis emulator.

The `--clean` check installs the two themes in separate directories, opens Studio in ten languages and restarts application processes. On Linux with Redis installed, add `--redis-server` to use it instead of Docker.

```sh
python tests/compatibility/installation.py --clean --output clean-install.json
```

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

Verify a real reboot separately on fresh Windows and Linux test machines. The probe creates publications, forms and leads. Install 1.3.1 on the machine and run the commands from a separate candidate checkout on that same machine. Replace `https://cms.test` with an HTTPS origin resolving to its local IP. Use `--ca` for a test certificate authority. Keep the same receipt outside the installation. Repeat all steps for Studio on a separate site with a different receipt, the `examples/studio` import and `--theme studio`.

Set temporary `MDHAPS_ADMIN_EMAIL` and `MDHAPS_ADMIN_PASSWORD` environment variables. Test sign-in, publication and lead receipt.

On each clean Windows and Linux candidate host run `installed` and `rebooted` with version `2.0.0-rc.1`. For Studio add `--theme studio` to both commands. Between steps reboot only the test server. Leave services untouched until the second check. The probe compares machine and boot IDs, checks automatic startup of the API, admin, theme and plugin host, and verifies saved publications and leads. Use a separate receipt for each server.

The example below covers the complete cycle starting with a previous release. To check the candidate itself, substitute its version in the first two commands and stop after the reboot check.

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Reboot the OS manually, set the variables again and wait for the services. The probe verifies a different boot on the same machine.

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Create and verify a backup, upgrade the site to 2.0.0-rc.1 and check old and new data.

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 2.0.0-rc.1 --receipt ../machine.json --disposable-site
```

Restore the 1.3.1 code and the backed-up data, keeping the receipt.

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Check the original publications and leads. Candidate-only data must be absent. Save results for each OS and theme. An automated process restart cannot establish a machine reboot.

The receipt check for one version produces a summary without site addresses, machine IDs or record IDs. Supply separate candidate files for both systems. Exit code 0 requires both operating systems and two different boots on each host. Authenticate the files separately.

```sh
python tests/compatibility/reboot_report.py --version 2.0.0-rc.1 ../windows-rc.json ../linux-rc.json
```

## Three pilot records

Keep the file outside the repository. Enter distinct anonymous codes for the service site, publication and catalog, and references for authorization and completed checks. Enter agreed RTO and RPO in seconds, the UTC start date, 30 consecutive days and daily report IDs. Each day record open critical issues, confirmed data losses and unexplained omissions. Enter zero only after reconciliation.

Transfer old records to a new template. Set `actual_rto_seconds` and `actual_rpo_seconds` to the measured values, which must meet the agreed limits. Each project requires evidence for all four checks in its template.

```bash
python tests/compatibility/pilot_readiness.py --template ../pilots.json
python tests/compatibility/pilot_readiness.py --check ../pilots.json
```

Completeness requires a submission or publication result, no losses or omissions throughout and no outstanding critical issues at the end. A blank form fails. The team reviews consent, underlying documents and the release decision.
