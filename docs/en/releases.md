# Source and manual releases

## What to download

Download all files from the same release on the [MDHAPS releases page](https://github.com/spbmolot/MDHAPS-CMS/releases). The filenames below are for version `1.3.1`.

| File                           | Purpose                                                                         |
| ------------------------------ | ------------------------------------------------------------------------------- |
| `mdhaps-1.3.1.tar.gz`          | Linux sources with installers and configuration examples                        |
| `mdhaps-1.3.1.zip`             | The same files in ZIP format for Windows                                        |
| `manifest.json`                | Git revision, tool versions, paths, sizes, permissions and SHA-256 of each file |
| `SHA256SUMS`                   | Checksums for both source archives and the manifest                             |
| `mdhaps-1.3.1-docs.zip`        | Offline manual in ten languages                                                 |
| `mdhaps-1.3.1-docs.zip.sha256` | Manual checksum                                                                 |

Use the project-named assets. GitHub’s automatic Source code archives may differ in content and checksums. Installation downloads dependencies over the network. To read the manual offline, extract the entire manual archive and open `index.html` in the resulting folder.

## Verify a download

Download your platform archive and `SHA256SUMS` into one folder. Confirm the repository, tag and checksum source before running the installer. A checksum detects corruption but cannot establish the publisher’s identity on its own. Stop on any mismatch and download matching files from the same release again.

On Linux, run these commands in the download folder. To check all three files together, download both archives and the manifest and run `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

On Windows, use PowerShell. Choose an unused extraction path.

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

After verification, open `mdhaps-1.3.1` and follow the [installation guide](installation.md). Keep the manifest and archive so you can restore this exact program version during a rollback.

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
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

The builder checks paths, file types, modes and contents in both archives against Git. It rejects links, case collisions, local environment files and common runtime data in source directories. Review the changes by hand before pushing. A path filter cannot detect a secret embedded in source code. Also review [licensing and attribution](licensing.md).

## Checks and drafts on GitHub

1. [CI](../../.github/workflows/ci.yml) tests SQLite and the [rollback check](../../.github/workflows/profile.yml) tests PostgreSQL through nginx. Both start with the code from `v1.0.0`, upgrade the schema from `026` to `028` and verify that the previous version and its data can be restored. To repeat the SQLite test locally, run `python deploy/installers/recovery_drill.py --require-node-build` in a Git clone with the release tag.
2. Test a candidate by manually running [Source distribution](../../.github/workflows/distribution.yml) in Actions. Linux and Windows build and verify both archives, extract the native format, check installer prerequisites and install dependencies from the lockfile.
3. Locate `mdhaps-source-Linux`, `mdhaps-source-Windows` and `mdhaps-offline-manual` in CI results. Artifact retention is set to 14 days. A manual run finishes without creating a release.
4. Only after deciding to release, push a new tag such as `v1.3.1` for the verified commit. Protect `v*` tags with repository rules. Tag creation runs CI and the upgrade and rollback test again. On success a separate job with `contents: write` checks the manifests, checksums and tagged commit. It attaches files from one source build and the separate manual build to an [unpublished draft](https://cli.github.com/manual/gh_release_create).
5. Open the draft, review the attachments and add migration and rollback instructions to the release notes. If the upload was interrupted, inspect any partial draft first. A maintainer publishes the release. [Publishing packages to npm](../../.github/workflows/release.yml) and [updating servers](../../.github/workflows/deploy.yml) are separate operations.

Both checks also cover `1.2.0` → `1.3.0` and the upgrade from `1.3.0` to current code without changing the schema. Run the command below to rehearse the latter upgrade and rollback locally. Compare content, files and source mappings.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```
