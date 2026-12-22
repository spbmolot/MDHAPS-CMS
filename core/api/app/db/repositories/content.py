"""Content repository"""

import re
from collections.abc import Sequence

from sqlalchemy import and_, case, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale
from app.db.repositories.base import BaseRepository
from app.db.utils.json_filters import ContentFieldFilter, json_filter_condition


class ContentRepository(BaseRepository[Content]):
    """Repository for Content model"""

    def __init__(self, session: AsyncSession):
        super().__init__(Content, session)

    async def get_by_slug(self, content_type_id: str, slug: str) -> Content | None:
        """Get content by content type and slug"""
        result = await self.session.execute(
            select(Content).where(Content.content_type_id == content_type_id, Content.slug == slug)
        )
        return result.scalar_one_or_none()

    def _apply_field_filters(self, query, field_filters: Sequence[ContentFieldFilter] | None):
        """AND whitelisted typed JSON-field predicates onto a content query."""
        if not field_filters:
            return query
        dialect = self.session.get_bind().dialect.name
        for field_filter in field_filters:
            query = query.where(json_filter_condition(field_filter, dialect))
        return query

    def _filter_tag(self, query, tag: str, locale: str | None):
        """Match the tags shown on the localized card before counting or paginating."""
        postgres = self.session.get_bind().dialect.name == "postgresql"
        fields = Content.fields
        if locale:
            # At most one translation per content and locale. Join only when
            # its tags replace the original under overlay_translation_fields.
            locale_id = (
                select(Locale.id).where(Locale.code == locale, Locale.is_active).scalar_subquery()
            )
            translated = ContentTranslation.fields["tags"]
            if postgres:
                kind = func.jsonb_typeof(translated)
                size = func.jsonb_array_length(translated)
            else:
                kind = func.json_type(ContentTranslation.fields, "$.tags")
                size = func.json_array_length(ContentTranslation.fields, "$.tags")
            # CASE guards jsonb_array_length from scalar input on PostgreSQL.
            has_tags = case(
                (kind == "array", size > 0),
                (
                    kind == ("string" if postgres else "text"),
                    translated.as_string().regexp_match(r"\S"),
                ),
                else_=False,
            )
            query = query.outerjoin(
                ContentTranslation,
                and_(
                    Content.status == "published",
                    ContentTranslation.content_id == Content.id,
                    ContentTranslation.locale_id == locale_id,
                    ContentTranslation.status == "published",
                    has_tags,
                ),
            )
            fields = func.coalesce(ContentTranslation.fields, Content.fields)

        # Exact, case-sensitive matching for CSV tags and legacy JSON arrays.
        tags = fields["tags"]
        if postgres:
            kind = func.jsonb_typeof(tags)
            # jsonb_array_elements_text cannot be called on a scalar.
            entries = func.jsonb_array_elements_text(case((kind == "array", tags))).table_valued(
                "value"
            )
            is_string = kind == "string"
        else:
            kind = func.json_type(fields, "$.tags")
            entries = func.json_each(fields, "$.tags").table_valued("value")
            is_string = kind == "text"
        matches_array = (
            select(1)
            .select_from(entries)
            .where(func.trim(entries.c.value, " \t\r\n") == tag)
            .correlate(Content, ContentTranslation)
            .exists()
        )
        conditions = [and_(kind == "array", matches_array)]
        if "," not in tag:
            token = rf"(^|,)\s*{re.escape(tag)}\s*(,|$)"
            conditions.append(and_(is_string, tags.as_string().regexp_match(token)))
        return query.where(or_(*conditions))

    def page_with_total(self, query, skip: int, limit: int, *columns, materialize: bool = True):
        """Share matching ids between an exact count and a page in REST order.

        Keep large field values out of the intermediate result. The left join
        preserves the count when a page is empty, e.g. after a deletion.
        """
        # Cheap type/status predicates can use independent covering indexes.
        # Materialization would force a sort of the entire archive per page.
        matched = query.cte("matched") if materialize else query.subquery("matched")
        dialect = self.session.get_bind().dialect
        if (
            materialize
            and dialect.name == "sqlite"
            and (dialect.server_version_info or ()) >= (3, 35)
        ):
            # SQLite otherwise expands this CTE twice, including the expensive
            # tag/translation join and JSON extraction. PostgreSQL shares it.
            matched = matched.prefix_with("MATERIALIZED")
        count = select(func.count().label("total")).select_from(matched).subquery()
        ids = (
            select(matched.c.id)
            .order_by(matched.c.created_at.desc(), matched.c.id)
            .offset(skip)
            .limit(limit)
            .subquery()
        )
        return (
            select(count.c.total, *columns)
            .select_from(count)
            .outerjoin(ids, true())
            .outerjoin(Content, Content.id == ids.c.id)
            .order_by(Content.created_at.desc(), Content.id)
        )

    async def tagged_page(
        self,
        content_type_id: str,
        status: str | None,
        tag: str,
        locale: str | None,
        skip: int,
        limit: int,
    ) -> tuple[list[Content], int]:
        """Evaluate localized tag replacement and CSV/array matching once."""
        query = select(Content.id, Content.created_at).where(
            Content.content_type_id == content_type_id
        )
        if status:
            query = query.where(Content.status == status)
        matches = self._filter_tag(query, tag, locale)
        rows = (
            await self.session.execute(self.page_with_total(matches, skip, limit, Content))
        ).all()
        return [item for _, item in rows if item is not None], rows[0].total

    async def get_by_type(
        self,
        content_type_id: str,
        status: str | None = None,
        skip: int = 0,
        limit: int = 100,
        sort_by: str | None = None,
        descending: bool = True,
        field_filters: Sequence[ContentFieldFilter] | None = None,
        tag: str | None = None,
        locale: str | None = None,
    ) -> list[Content]:
        """Get content by type with optional status filter.

        The default ordering is the historical REST ordering. Callers that pass
        sort_by get a whitelisted scalar column instead; GraphQL uses this for
        its explicit sort parameter without changing REST behaviour.
        """
        query = select(Content).where(Content.content_type_id == content_type_id)

        if status:
            query = query.where(Content.status == status)
        if tag:
            query = self._filter_tag(query, tag, locale)
        query = self._apply_field_filters(query, field_filters)

        sortable = {
            "created_at": Content.created_at,
            "published_at": Content.published_at,
            "updated_at": Content.updated_at,
            "slug": Content.slug,
        }
        if sort_by is None:
            query = query.order_by(Content.created_at.desc(), Content.id.asc())
        else:
            column = sortable.get(sort_by)
            if column is None:
                raise ValueError(f"Unsupported content sort column: {sort_by}")
            direction = column.desc() if descending else column.asc()
            # id is a deterministic tie-breaker for equal timestamps/slugs.
            query = query.order_by(direction, Content.id.asc())

        query = query.offset(skip).limit(limit)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count_by_type(
        self,
        content_type_id: str,
        status: str | None = None,
        field_filters: Sequence[ContentFieldFilter] | None = None,
        tag: str | None = None,
        locale: str | None = None,
    ) -> int:
        """Count content rows of a type with the same visibility filter as lists."""
        query = select(func.count(Content.id)).where(Content.content_type_id == content_type_id)
        if status:
            query = query.where(Content.status == status)
        if tag:
            query = self._filter_tag(query, tag, locale)
        query = self._apply_field_filters(query, field_filters)
        result = await self.session.execute(query)
        return result.scalar() or 0

    async def get_published(
        self, content_type_id: str | None = None, skip: int = 0, limit: int = 100
    ) -> list[Content]:
        """Get published content"""
        query = (
            select(Content)
            .options(selectinload(Content.creator))
            .where(Content.status == "published")
        )

        if content_type_id:
            query = query.where(Content.content_type_id == content_type_id)

        query = query.order_by(Content.published_at.desc()).offset(skip).limit(limit)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def slug_exists(
        self, content_type_id: str, slug: str, exclude_id: str | None = None
    ) -> bool:
        """Check if slug exists for given content type"""
        query = select(Content.id).where(
            Content.content_type_id == content_type_id, Content.slug == slug
        )

        if exclude_id:
            query = query.where(Content.id != exclude_id)

        result = await self.session.execute(query)
        return result.scalar_one_or_none() is not None
