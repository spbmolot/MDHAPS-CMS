"""Portable typed predicates for whitelisted keys inside Content.fields.

SQLite json_extract already returns typed JSON values. PostgreSQL's ->> text
extraction does not, so the extraction helpers below cast there explicitly.
All keys and values are bound parameters; no client input is concatenated into
SQL text.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, case, cast, func
from sqlalchemy.sql import ColumnElement

from app.db.core_models import Content

TEXT_TYPES = {"text", "textarea", "richtext"}
EXACT_STRING_TYPES = {"select", "image", "file", "relation"}

OPERATORS_BY_TYPE = {
    "text": {"eq", "ne", "contains"},
    "textarea": {"eq", "ne", "contains"},
    "richtext": {"eq", "ne", "contains"},
    "select": {"eq"},
    "image": {"eq"},
    "file": {"eq"},
    "relation": {"eq"},
    "number": {"eq", "ne", "lt", "lte", "gt", "gte"},
    "boolean": {"eq"},
    "date": {"eq", "lt", "lte", "gt", "gte"},
    "datetime": {"eq", "lt", "lte", "gt", "gte"},
}

# A timezone suffix explicitly present in an ISO datetime string. Used only in
# the PostgreSQL branch to make naive values mean UTC instead of the server
# TimeZone setting.
_TZ_SUFFIX_PATTERN = r"(z|[t ].*[+-]\d{2}(?::?\d{2})?)$"


@dataclass(frozen=True)
class ContentFieldFilter:
    """One validated operator against one declared content field."""

    name: str
    field_type: str
    operator: str
    value: Any


def _string_value(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("string filter value must be a string")
    return value


def _number_value(value: Any) -> float:
    if not isinstance(value, int | float) or isinstance(value, bool):
        raise ValueError("number filter value must be numeric")
    return float(value)


def _boolean_value(value: Any) -> bool:
    if not isinstance(value, bool):
        raise ValueError("boolean filter value must be a boolean")
    return value


def _date_value(value: Any) -> date:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise ValueError("date filter value must be a date")
    return value


def _datetime_value(value: Any) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError("datetime filter value must be a datetime")
    return value


def _sqlite_datetime_text(value: datetime) -> str:
    """Canonical UTC text matching SQLite strftime('%Y-%m-%d %H:%M:%f')."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    value = value.astimezone(UTC)
    milliseconds = value.microsecond // 1000
    return value.strftime("%Y-%m-%d %H:%M:%S") + f".{milliseconds:03d}"


def _utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _extracted(field_name: str, field_type: str, dialect: str) -> tuple[ColumnElement, Any]:
    """Return the JSON extraction expression and an input-value adapter."""
    json_value = Content.fields[field_name]

    if field_type in TEXT_TYPES | EXACT_STRING_TYPES:
        return json_value.as_string(), _string_value
    if field_type == "number":
        return json_value.as_float(), _number_value
    if field_type == "boolean":
        return json_value.as_boolean(), _boolean_value
    if field_type == "date":
        if dialect == "postgresql":
            return cast(json_value.as_string(), Date), _date_value
        return func.date(json_value.as_string()), lambda value: _date_value(value).isoformat()
    if field_type == "datetime":
        if dialect == "postgresql":
            text = json_value.as_string()
            # PostgreSQL casts timezone-less input in the server's TimeZone.
            # Appending +00:00 to naive values makes the storage contract explicit:
            # naive datetimes are UTC, offset-bearing ones keep their offset.
            zoned = case(
                # datetime.fromisoformat also accepts a bare date; make that
                # explicit midnight UTC rather than producing invalid SQL text.
                (text.op("~")(r"^\d{4}-\d{2}-\d{2}$"), func.concat(text, "T00:00:00+00:00")),
                (text.op("~*")(_TZ_SUFFIX_PATTERN), text),
                else_=func.concat(text, "+00:00"),
            )
            return cast(zoned, DateTime(timezone=True)), lambda value: _utc_datetime(_datetime_value(value))
        return (
            func.strftime("%Y-%m-%d %H:%M:%f", json_value.as_string()),
            lambda value: _sqlite_datetime_text(_datetime_value(value)),
        )
    raise ValueError(f"Filtering is not supported for field type '{field_type}'")


def json_filter_condition(field_filter: ContentFieldFilter, dialect: str) -> ColumnElement:
    """Build one parameterized SQLAlchemy predicate for a validated filter."""
    allowed = OPERATORS_BY_TYPE.get(field_filter.field_type, set())
    if field_filter.operator not in allowed:
        raise ValueError(
            f"Operator '{field_filter.operator}' is not supported for "
            f"field type '{field_filter.field_type}'"
        )

    expression, adapt = _extracted(field_filter.name, field_filter.field_type, dialect)
    value = adapt(field_filter.value)
    operator = field_filter.operator

    if operator == "eq":
        return expression == value
    if operator == "ne":
        return expression != value
    if operator == "lt":
        return expression < value
    if operator == "lte":
        return expression <= value
    if operator == "gt":
        return expression > value
    if operator == "gte":
        return expression >= value
    if operator == "contains":
        # LIKE is case-insensitive for ASCII on stock SQLite but case-sensitive
        # on PostgreSQL. Substring functions are case-sensitive on both, and
        # they also make % and _ ordinary characters rather than wildcards.
        if dialect == "postgresql":
            return func.strpos(expression, value) > 0
        return func.instr(expression, value) > 0
    raise ValueError(f"Unsupported filter operator '{operator}'")
