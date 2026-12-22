"""Literal title and slug searches shared by editorial list views."""

from fastapi import HTTPException
from sqlalchemy import Connection, func, or_, text
from sqlalchemy.ext.asyncio import AsyncSession


def _sqlite_search(connection: Connection) -> None:
    if not connection.info.get("editor_search"):
        connection.connection.create_function("editor_fold", 1, lambda s: str(s or "").casefold())
        connection.info["editor_search"] = True


async def title_match(session: AsyncSession, term: str, *columns):
    """Match a substring without treating percent signs or underscores as wildcards."""
    if "\0" in term:
        raise HTTPException(422, "Invalid search")
    connection = await session.connection()
    if connection.dialect.name == "sqlite":
        await connection.run_sync(_sqlite_search)
        return or_(
            *(func.editor_fold(c).contains(term.casefold(), autoescape=True) for c in columns)
        )

    # PostgreSQL clusters initialized with the C locale fold ASCII only.
    # Check the system Unicode collation once per pooled connection.
    if "editor_use_icu" not in connection.info:
        connection.info["editor_use_icu"] = await session.scalar(
            text(
                """SELECT datctype IN ('C', 'POSIX') AND EXISTS (
                    SELECT 1 FROM pg_catalog.pg_collation
                    WHERE collname = 'und-x-icu' AND collnamespace = 'pg_catalog'::regnamespace
                ) FROM pg_catalog.pg_database WHERE datname = current_database()"""
            )
        )
    use_icu = connection.info["editor_use_icu"]
    return or_(
        *(
            (c.collate("und-x-icu") if use_icu else c).icontains(term, autoescape=True)
            for c in columns
        )
    )
