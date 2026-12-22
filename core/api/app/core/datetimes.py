"""Datetime helpers shared by API validation and background workers."""

from datetime import UTC, datetime


def normalize_datetime_to_utc(value: datetime | None) -> datetime | None:
    """Return an aware UTC datetime.

    Naive input is already stored/interpreted by the application as UTC; aware
    input is converted. Centralizing this rule keeps SQLite (which returns
    naive datetimes) and PostgreSQL timestamptz comparable without mixing
    naive and aware values in Python.
    """
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def utc_now() -> datetime:
    """Current time in the canonical representation used by scheduling."""
    return datetime.now(UTC)


def is_future_utc(value: datetime | None, now: datetime) -> bool:
    """Whether a stored or user-supplied datetime is still in the future."""
    normalized = normalize_datetime_to_utc(value)
    reference = normalize_datetime_to_utc(now)
    return normalized is not None and reference is not None and normalized > reference
