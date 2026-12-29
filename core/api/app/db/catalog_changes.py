"""Coalesced transactional invalidations for independent editorial readers."""
from dataclasses import dataclass

from sqlalchemy import BigInteger, event, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.db import catalog_ddl_v1, translation_ddl_v2
from app.db.base import Base


class CatalogChange(Base):
    __tablename__ = "catalog_changes"

    # No FK: a deleted source must invalidate cached links and translations too.
    content_id: Mapped[str] = mapped_column(primary_key=True)
    revision: Mapped[int] = mapped_column(BigInteger, index=True)


@event.listens_for(Base.metadata, "after_create")
def install_triggers(metadata, connection, tables, **kwargs):
    if CatalogChange.__table__ in tables:
        catalog_ddl_v1.install(connection)
        translation_ddl_v2.install(connection)


@dataclass(frozen=True)
class Watermark:
    high: int
    pending: tuple[int, ...] = ()


async def changes_since(
    session: AsyncSession, since: Watermark | None, *, limit: int | None = None
) -> tuple[Watermark, set[str]]:
    """Track PostgreSQL snapshots, including writers that commit out of order.

    A transaction still open at the last read may commit with an id below the
    high-water mark. Remember just these exceptions instead of replaying every
    saved page behind one long-running transaction on every poll.
    """
    if session.get_bind().dialect.name == "postgresql":
        row = (
            await session.execute(
                text(
                    "SELECT txid_snapshot_xmax(s) - 1, ARRAY(SELECT txid_snapshot_xip(s)) "
                    "FROM txid_current_snapshot() AS s"
                )
            )
        ).one()
        watermark = Watermark(row[0], tuple(row[1]))
    else:
        watermark = Watermark(await session.scalar(select(func.max(CatalogChange.revision))) or 0)
    if since is None:
        return watermark, set()
    changed = CatalogChange.revision > since.high
    if since.pending:
        changed |= CatalogChange.revision.in_(since.pending)
    # Consumers doing an existence check or falling back to a full rebuild
    # must not materialize the entire journal after a bulk import. A truncated
    # result must never be applied as an incremental update.
    query = select(CatalogChange.content_id).where(changed)
    ids = await session.scalars(query.limit(limit) if limit is not None else query)
    return watermark, set(ids)
