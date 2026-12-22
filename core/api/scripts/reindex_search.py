"""Rebuild the Meilisearch content index from the database.

New and changed content is indexed automatically; run this once for content
created before indexing was enabled, or after the index was lost.

Usage (from core/api, with the same .env the API uses):
    python scripts/reindex_search.py [--type post]
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.core.search import init_meilisearch  # noqa: E402
from app.db import models  # noqa: E402,F401  (register all mappers)
from app.db.session import close_db  # noqa: E402
from app.services.search_indexer import reindex  # noqa: E402


async def main(content_type: str | None) -> int:
    settings = get_settings()
    if not settings.search_enabled:
        print("Search is disabled. Set SEARCH_ENABLED=true before rebuilding.", file=sys.stderr)
        return 1
    await init_meilisearch(settings)
    try:
        total = await reindex(content_type)
    finally:
        await close_db()
    print(f"Indexed {total} content entries")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--type", dest="content_type", help="only this content type")
    sys.exit(asyncio.run(main(parser.parse_args().content_type)))
