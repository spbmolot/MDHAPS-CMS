"""Add missing WebP previews for earlier uploads. Run from core/api."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import models  # noqa: E402,F401 (register all mappers)
from app.db.session import close_db  # noqa: E402
from app.services.media_variants import backfill  # noqa: E402


async def main() -> None:
    try:
        print(f"Generated previews for {await backfill()} images")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
