"""Consume the transactional search and theme queues outside the HTTP process."""
import asyncio

from app.config import get_settings
from app.core.logging import get_logger
from app.core.search import close_meilisearch, init_meilisearch
from app.db import core_models  # noqa: F401  # Register content and user relationships
from app.db.session import close_db, init_db
from app.services.sync_jobs import enabled_channels, worker


async def run() -> None:
    settings = get_settings()
    channels = enabled_channels()
    if not settings.sync_external_worker or not channels:
        raise SystemExit("Set SYNC_EXTERNAL_WORKER=true and configure the theme or search")
    await init_db(settings)
    try:
        if "search" in channels:
            try:
                await init_meilisearch(settings)
            except Exception as exc:
                # Search retries its connection on demand. Keep the theme queue moving.
                get_logger(__name__).warning("Search unavailable", error=type(exc).__name__)
        async with asyncio.TaskGroup() as tasks:
            for channel in channels:
                tasks.create_task(worker(channel))
    finally:
        try:
            if "search" in channels:
                await close_meilisearch()
        finally:
            await close_db()


if __name__ == "__main__":
    asyncio.run(run())
