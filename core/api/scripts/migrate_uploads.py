"""Move media uploaded before UPLOADS_DIR was unified into the served directory.

Older versions saved uploads to <repo>/core/content/uploads while /uploads was
served from <repo>/content/uploads, so those files returned 404. This script
moves them into settings.uploads_dir and fixes media.storage_path.
Public URLs (/uploads/<name>) do not change. Safe to run more than once.

Usage (from core/api, with the same .env the API uses):
    python scripts/migrate_uploads.py [--dry-run] [--legacy-dir PATH]
"""

import argparse
import asyncio
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import models  # noqa: E402,F401  (register all mappers)
from app.db.core_models import Media  # noqa: E402
from app.db.session import close_db, get_session_context  # noqa: E402

DEFAULT_LEGACY_DIR = Path(__file__).resolve().parents[2] / "content" / "uploads"


def move_files(legacy_dir: Path, uploads_dir: Path, dry_run: bool) -> list[Path]:
    """Move every file from legacy_dir to uploads_dir, keeping subfolders.

    Returns files that could not be moved because the target already exists.
    """
    conflicts = []
    for src in sorted(p for p in legacy_dir.rglob("*") if p.is_file()):
        dst = uploads_dir / src.relative_to(legacy_dir)
        if dst.exists():
            conflicts.append(src)
            continue
        print(f"move {src} -> {dst}")
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
    return conflicts


async def fix_storage_paths(
    legacy_dir: Path, uploads_dir: Path, skip: set[Path], dry_run: bool
) -> int:
    """Point media.storage_path at the new location for rows under legacy_dir."""
    updated = 0
    async with get_session_context() as session:
        for media in (await session.execute(select(Media))).scalars():
            path = Path(media.storage_path)
            if not path.is_relative_to(legacy_dir) or path in skip:
                continue
            new_path = uploads_dir / path.relative_to(legacy_dir)
            print(f"db   {media.id}: {path} -> {new_path}")
            media.storage_path = str(new_path)
            updated += 1
        if not dry_run:
            await session.commit()
    await close_db()
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="only print what would change")
    parser.add_argument("--legacy-dir", type=Path, default=DEFAULT_LEGACY_DIR)
    args = parser.parse_args()

    legacy_dir = args.legacy_dir.resolve()
    uploads_dir = get_settings().uploads_dir.resolve()
    if legacy_dir == uploads_dir:
        print("Legacy and current upload directories are the same, nothing to do.")
        return 0

    conflicts = []
    if legacy_dir.is_dir():
        conflicts = move_files(legacy_dir, uploads_dir, args.dry_run)
    else:
        print(f"No legacy directory at {legacy_dir}, checking the database only.")

    updated = asyncio.run(fix_storage_paths(legacy_dir, uploads_dir, set(conflicts), args.dry_run))
    print(f"Database rows {'to update' if args.dry_run else 'updated'}: {updated}")

    if conflicts:
        print("Not moved, a file with the same name already exists in the target:")
        for path in conflicts:
            print(f"  {path}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
