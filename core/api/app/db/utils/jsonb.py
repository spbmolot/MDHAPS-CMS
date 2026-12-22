"""JSONB query utilities for PostgreSQL"""

from typing import Any

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import ColumnElement


def jsonb_contains(column: ColumnElement, value: dict[str, Any]) -> ColumnElement:
    """
    Check if JSONB column contains all key-value pairs

    Uses @> operator which is optimized with GIN index

    Example:
        query = select(Content).where(
            jsonb_contains(Content.fields, {"status": "active", "featured": True})
        )

    SQL: WHERE fields @> '{"status": "active", "featured": true}'
    """
    return column.op("@>")(value)


def jsonb_path(column: ColumnElement, *path: str) -> ColumnElement:
    """
    Extract value from JSONB using path

    Example:
        query = select(Content).where(
            jsonb_path(Content.fields, "author", "name") == "John Doe"
        )

    SQL: WHERE fields->'author'->>'name' = 'John Doe'
    """
    return func.jsonb_extract_path_text(column, *path)


def jsonb_has_key(column: ColumnElement, key: str) -> ColumnElement:
    """
    Check if JSONB has key

    Uses ? operator which is optimized with GIN index

    Example:
        query = select(Content).where(
            jsonb_has_key(Content.fields, "title")
        )

    SQL: WHERE fields ? 'title'
    """
    return column.op("?")(key)


def jsonb_has_any_key(column: ColumnElement, keys: list[str]) -> ColumnElement:
    """
    Check if JSONB has any of the keys

    Uses ?| operator

    Example:
        query = select(Content).where(
            jsonb_has_any_key(Content.fields, ["title", "name"])
        )

    SQL: WHERE fields ?| ARRAY['title', 'name']
    """
    return column.op("?|")(keys)


def jsonb_has_all_keys(column: ColumnElement, keys: list[str]) -> ColumnElement:
    """
    Check if JSONB has all of the keys

    Uses ?& operator

    Example:
        query = select(Content).where(
            jsonb_has_all_keys(Content.fields, ["title", "body", "author"])
        )

    SQL: WHERE fields ?& ARRAY['title', 'body', 'author']
    """
    return column.op("?&")(keys)


def jsonb_array_contains(column: ColumnElement, value: Any) -> ColumnElement:
    """
    Check if JSONB array contains value

    Example:
        query = select(Content).where(
            jsonb_array_contains(Content.fields["tags"], "featured")
        )

    SQL: WHERE fields->'tags' @> '"featured"'
    """
    return column.op("@>")(func.to_jsonb(value))


def jsonb_delete_key(column: ColumnElement, key: str) -> ColumnElement:
    """
    Remove key from JSONB (for UPDATE queries)

    Example:
        stmt = (
            update(Content)
            .where(Content.id == content_id)
            .values(fields=jsonb_delete_key(Content.fields, "deprecated_field"))
        )

    SQL: UPDATE content SET fields = fields - 'deprecated_field'
    """
    return column.op("-")(key)


def jsonb_set_value(column: ColumnElement, path: list[str], value: Any) -> ColumnElement:
    """
    Set value at JSONB path

    Example:
        stmt = (
            update(Content)
            .where(Content.id == content_id)
            .values(
                fields=jsonb_set_value(Content.fields, ["author", "name"], "Jane Doe")
            )
        )

    SQL: UPDATE content SET fields = jsonb_set(fields, '{author, name}', '"Jane Doe"')
    """
    return func.jsonb_set(column, path, func.to_jsonb(value))
