"""Enforcement shared by the editorial workspace, direct writes and the scheduler."""

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.editorial import EditorialPolicy


async def require_review(session: AsyncSession, *, lock: bool = True) -> bool:
    """Keep the policy stable through a release, including a simultaneous policy change.

    The migration seeds the row. Fresh databases created directly from metadata have
    no row until the first settings write and retain the historical default.
    """
    if lock and session.get_bind().dialect.name == "sqlite":
        # SQLite has no SELECT FOR SHARE. Acquire the write lock in this transaction.
        return bool(
            await session.scalar(
                update(EditorialPolicy)
                .where(EditorialPolicy.id == 1)
                .values(enabled=EditorialPolicy.enabled)
                .returning(EditorialPolicy.enabled)
            )
        )
    query = select(EditorialPolicy.enabled).where(EditorialPolicy.id == 1)
    if lock:
        query = query.with_for_update(read=True)
    return bool(await session.scalar(query))


async def check_direct_release(session: AsyncSession) -> None:
    if await require_review(session):
        raise HTTPException(
            409,
            {
                "code": "independent_review_required",
                "message": "Save as a draft and ask a different editor to approve it in the editorial workspace.",
            },
        )
