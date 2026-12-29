"""Copy a local release without deploying the developer's runtime data.

Used by both installers. Keep the source path and managed file list in the
administrator-only backups directory, separately from the portable data archive.
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

SOURCE_DIRS = ("core/admin", "core/api", "core/plugin-host", "deploy", "docs", "examples",
               "infra", "licenses", "packages", "tests", "themes", "tools")
ROOT_FILES = (".node-version", ".eslintrc.json", ".prettierrc.json", "package.json", "pnpm-lock.yaml",
              "pnpm-workspace.yaml", "tsconfig.json", "turbo.json", "playwright.config.ts",
              "install.js", "start.js", "docker-compose.yml", "README.md", "README.ru.md",
              "LICENSE", "THIRD_PARTY_NOTICES.md", "CONTRIBUTING.md", "CONTRIBUTING.ru.md",
              "SECURITY.md", "SECURITY.ru.md", ".gitattributes", ".prettierignore")
REQUIRED = ("package.json", "pnpm-lock.yaml", "core/api/app/db/init_db.py",
            "core/admin/package.json", "core/plugin-host/package.json", "themes/default/package.json")
SKIP = {"node_modules", "venv", ".venv", ".git", ".next", ".turbo", "dist", "__pycache__",
        ".pytest_cache", ".ruff_cache", ".mypy_cache", "coverage", "test-results", "playwright-report"}


def files(folder: Path) -> dict[str, Path]:
    """Return only application files. Installed runtime paths are never candidates for deletion."""
    found = {}
    for directory in SOURCE_DIRS:
        base = folder / directory
        if base.resolve() != base:
            raise ValueError(f"Unexpected linked directory: {base}")
        for root, dirs, entries in os.walk(base):
            current = Path(root)
            dirs[:] = [d for d in dirs if d not in SKIP and (current / d).resolve() == current / d
                       and current / d != folder / "core/api/content"]
            for name in entries:
                path = current / name
                if (name.startswith(".env") and name != ".env.example") or name.endswith(
                    (".db", ".sqlite", ".sqlite3", ".pyc", ".log", ".tsbuildinfo", ".pem", ".key")
                ):
                    continue
                if path.is_file() and path.resolve() == path:
                    found[path.relative_to(folder).as_posix()] = path
    for name in ROOT_FILES:
        path = folder / name
        if path.is_file() and path.resolve() == path:
            found[name] = path
    for name in REQUIRED:
        if name not in found:
            raise ValueError(f"Missing release file {name} in {folder}")
    return found


def copy_files(source: dict[str, Path], destination: Path) -> None:
    for relative, path in source.items():
        target = destination / relative
        if target.is_symlink() or target.resolve() != target:
            raise ValueError(f"Unexpected link: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        # Replacing the file also handles an interrupted previous copy.
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
        try:
            shutil.copy2(path, temporary)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def _record(metadata: Path, source: str | None, managed: set[str]):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=metadata.parent, delete=False) as out:
        json.dump({"source": source, "files": sorted(managed)}, out)
    Path(out.name).replace(metadata)


def sync(site: Path, source: Path | None, *, initial=False, check=False, checkpoint: Path | None = None):
    site = site.resolve(strict=True)
    backups = site / "backups"
    if backups.resolve() != backups:
        raise ValueError("Unexpected backup directory link")
    metadata = backups / "local-release.json"
    previous = json.loads(metadata.read_text(encoding="utf-8")) if metadata.exists() else {}
    if source is None:
        if not previous.get("source"):
            raise ValueError("Set MDHAPS_SOURCE_DIR for the first update of a local installation")
        source = Path(previous["source"])
    source = source.resolve(strict=True)
    rollback = source.parent == backups and source.name.startswith("source-")
    if site.is_relative_to(source) or (source.is_relative_to(site) and not rollback):
        raise ValueError("Use distinct directories for the installation and the local release")
    new = files(source)
    old = {} if initial and not (site / "package.json").exists() else files(site)
    if check:
        return
    backups.mkdir(mode=0o700, exist_ok=True)
    if checkpoint is not None:
        if checkpoint.parent.resolve() != backups or not checkpoint.name.startswith("source-"):
            raise ValueError("Invalid source checkpoint")
        # An interruption must not expose a partial snapshot as a rollback target.
        with tempfile.TemporaryDirectory(dir=backups) as tmp:
            staged = Path(tmp) / "source"
            staged.mkdir(mode=0o700)
            copy_files(old, staged)
            staged.rename(checkpoint)
    # Only prune previously managed release files, including migrations added
    # by a failed update. Do not remove site-specific untracked additions.
    managed = set(previous.get("files", ()))
    obsolete = managed.intersection(old).difference(new)
    if previous:
        # Include new migrations even if the copy fails before all files are installed.
        _record(metadata, previous.get("source"), managed.union(new))
    copy_files(new, site)
    for relative in obsolete:
        old[relative].unlink()
    _record(metadata, previous.get("source") if rollback else str(source), set(new))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--source", type=Path, default=os.getenv("MDHAPS_SOURCE_DIR") or None)
    parser.add_argument("--initial", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--checkpoint", type=Path)
    try:
        sync(**vars(parser.parse_args()))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
