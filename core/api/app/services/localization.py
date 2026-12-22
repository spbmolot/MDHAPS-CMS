"""Atomic field translations shared by GraphQL and the search index."""

from typing import Any


def overlay_translation_fields(
    original: dict[str, Any], translation_fields: dict[str, Any] | None
) -> dict[str, Any]:
    """Keep empty translations out, replace non-empty groups and lists as a unit.

    Mirrors overlayTranslatedFields in the default theme. Zero and False are real
    translations. Neither side is mutated and list positions are never merged.
    """
    merged = dict(original or {})
    for key, value in (translation_fields or {}).items():
        if (
            (isinstance(value, str) and value.strip())
            or (isinstance(value, list | dict) and value)
            or isinstance(value, int | float)
        ):
            merged[key] = value
    return merged
