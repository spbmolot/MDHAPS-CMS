"""Index reader shared by exact tag filtering and related articles."""
from sqlalchemy import Column, Index, String, Table, Text, and_, event, or_, select

from app.db import tag_ddl_v1
from app.db.base import Base
from app.db.core_models import Content

tag_index = Table(
    "content_tag_index",
    Base.metadata,
    Column("content_id", String, nullable=False),
    Column("locale_id", String, nullable=False),
    Column("prefix", String(tag_ddl_v1.PREFIX), nullable=False),
    Column("tag", Text, nullable=False),
    Index("ix_tag_lookup", "prefix", "locale_id", "content_id"),
    Index("ix_tag_owner", "content_id", "locale_id"),
)


@event.listens_for(Base.metadata, "after_create")
def _install(metadata, connection, tables, **kwargs):
    if tag_index in tables:
        tag_ddl_v1.install(connection, backfill=True)


def matching_tags(query, tags, locale):
    """Exactly one set of visible tags per article, before sorting or paging."""
    from app.db.models.translation import Locale

    idx = tag_index.c
    query = query.join(tag_index, idx.content_id == Content.id).where(
        idx.prefix.in_({tag[:tag_ddl_v1.PREFIX] for tag in tags}),
        idx.tag.in_(tags),
    )
    if not locale:
        return query.where(idx.locale_id == "")

    translated = select(Locale.id).where(Locale.code == locale, Locale.is_active).scalar_subquery()
    overrides = tag_index.alias("overrides")
    replaced = (
        select(1)
        .select_from(overrides)
        .where(overrides.c.content_id == idx.content_id, overrides.c.locale_id == translated)
        .correlate(tag_index)
        .exists()
    )
    return query.where(
        idx.locale_id.in_(["", translated]),
        or_(
            and_(idx.locale_id == "", or_(Content.status != "published", ~replaced)),
            and_(idx.locale_id != "", Content.status == "published"),
        ),
    )
