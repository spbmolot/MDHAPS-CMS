"""Join bounded anonymous traffic totals with the published editorial catalogue."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import unquote

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import analytics
from app.core.datetimes import normalize_datetime_to_utc
from app.db.core_models import Content
from app.db.models.translation import Locale
from app.security.auth import TokenData
from app.services.insight_metrics import metrics_sync
from app.services.themes import load_theme_settings
from app.services.translation_state import translation_cells

# Keep CMS references out of paths that belong to indexes or application routes.
ROUTES = {"blog": "post", "services": "service", "specialists": "specialist"}
RESERVED = {"admin", "api", "uploads", "preview", "forms"}
Key = tuple[str, str]
Row = dict[str, Any]


def _route(path: str, locales: set[str], studio: bool) -> tuple[Key, str] | None:
    if not path.startswith("/") or any(c in path for c in ("//", "\\", "?", "#")):
        return None
    parts = path.strip("/").split("/") if path.strip("/") else []
    locale = parts.pop(0) if parts and parts[0] in locales else ""
    if not parts:
        return (("page", "home"), locale) if studio else None
    if len(parts) == 1 and parts[0] not in RESERVED:
        if parts[0] in ({"services", "specialists"} if studio else {"about", "blog", "search"}):
            return None
        kind = "page"
    elif len(parts) == 2 and parts[0] in ROUTES:
        kind = ROUTES[parts[0]]
    else:
        return None
    slug = unquote(parts[-1])
    if not slug or len(slug) > 255 or any(c in slug for c in "/\\?#\0") or slug in {".", ".."}:
        return None
    return (kind, slug), locale


async def editorial(
    session: AsyncSession, metrics: Row, today: date
) -> tuple[list[Row], list[Row]]:
    """Match on both type and slug. Count demand for the requested language, not the fallback."""
    if not metrics["pages"] and not metrics["demand"]:
        return [], []
    studio = load_theme_settings(get_settings())["active"] == "studio"
    locales = set(await session.scalars(select(Locale.code).where(Locale.is_active)))
    views: dict[Key, int] = defaultdict(int)
    paths: dict[Key, str] = {}
    demand: dict[tuple[Key, str], int] = defaultdict(int)
    localized: dict[tuple[Key, str], str] = {}
    for row in metrics["pages"]:
        if route := _route(row["path"], locales, studio):
            key, _ = route
            views[key] += row["views"]
            paths.setdefault(key, row["path"])
    for row in metrics["demand"]:
        if route := _route(row["path"], locales, studio):
            key, prefix = route
            language = prefix or row["locale"]
            if language in locales:
                demand[key, language] += row["views"]
                localized.setdefault((key, language), row["path"])

    wanted = set(views) | {key for key, _ in demand}
    if not wanted:
        return [], []
    updates, translations = [], []
    originals = {}
    # Filter on slugs in SQL, then check the exact pair. The two reports can cover
    # up to 1,000 distinct slugs. Fetch no body, translations or unpublished fields.
    rows = await session.execute(
        select(
            Content.id,
            Content.content_type_id,
            Content.slug,
            Content.fields["title"].as_string().label("title"),
            Content.updated_at,
        )
        .where(
            Content.status == "published",
            Content.content_type_id.in_({k for k, _ in wanted}),
            Content.slug.in_({s for _, s in wanted}),
        )
        .order_by(Content.id)
    )
    for item in rows:
        key = item.content_type_id, item.slug
        if key not in wanted:
            continue
        info = {
            "slug": item.slug,
            "content_type": key[0],
            "title": str(item.title or item.slug)[:300],
        }
        if views.get(key, 0) >= 10 and (updated := normalize_datetime_to_utc(item.updated_at)):
            age = (today - updated.date()).days
            if age >= 90:
                updates.append({**info, "path": paths[key], "views": views[key], "age_days": age})
        originals[item.id] = key, info
    if originals and demand:
        cells = await translation_cells(session)
        rows = await session.execute(
            cells.where(
                Content.id.in_(originals),
                Content.status == "published",
                Locale.code.in_({language for _, language in demand}),
            )
        )
        for row in rows:
            key, info = originals[row.content_id]
            pair = key, row.code
            if row.state == "published" or pair not in demand:
                continue
            translations.append(
                {
                    **info,
                    "content_id": row.content_id,
                    "state": row.state,
                    "locale": row.code,
                    "views": demand[pair],
                    "path": localized[pair],
                }
            )
    updates.sort(key=lambda r: (-r["views"], -r["age_days"], r["path"]))
    translations.sort(key=lambda r: (-r["views"], r["locale"], r["path"]))
    return updates[:15], translations[:15]


def recommend(report: Row) -> list[Row]:
    """At most one evidenced action per category. Avoid advice based on isolated events."""
    actions = []
    if report["declines"]:
        actions.append({"kind": "declines", "index": 0})
    stops = [
        (row["fields"][0]["stops"], i)
        for i, row in enumerate(report["funnel"])
        if row["fields"] and not row.get("incomplete")
    ]
    if stops:
        count, index = max(stops, key=lambda pair: pair[0])
        if count >= 3:
            actions.append({"kind": "funnel", "index": index})
    for kind, number, minimum in [
        ("gaps", "searches", 3),
        ("translations", "views", 5),
        ("updates", "views", 10),
        ("sources", "submits", 2),
    ]:
        if kind == "sources" and set(report.get("form_warnings", ())) & {"pending", "unmatched"}:
            continue
        for index, row in enumerate(report[kind]):
            if row[number] >= minimum and (kind != "sources" or row["path"]):
                actions.append({"kind": kind, "index": index})
                break
    return actions


def for_editor(report: Row, user: TokenData) -> Row:
    """Recheck permissions for every read of a shared snapshot, including recommendations."""
    if not report["enabled"]:
        return report
    content = user.can("content:read")
    translate = content and user.can("translations:read") and user.can("versions:read")
    result = {
        **report,
        "can_content": content,
        "can_translate": translate,
        "can_forms": user.can("forms:manage"),
    }
    # Older archives only carry combined language counts. Keep the original
    # snapshot immutable and do not attribute its stops to any specific translation.
    legacy = "form_warnings" not in report
    if legacy:
        result["form_warnings"] = ["legacy"]
        result["funnel"] = [dict(row, incomplete=True) for row in report["funnel"]]
    if not content:
        result["updates"] = []
    if not translate:
        result["translations"] = []
    result["recommendations"] = [
        a
        for a in report["recommendations"]
        if result[a["kind"]] and not (legacy and a["kind"] in {"funnel", "sources"})
    ]
    return result


async def build_report(
    session: AsyncSession, start: date, end: date, now: datetime, retention: int
) -> Row:
    updates: list[Row]
    translations: list[Row]
    # SQL intervals are half-open. Display dates are inclusive on both ends.
    if not analytics.analytics_enabled():
        return {"enabled": False}
    # Physical TTL deletion is asynchronous. Never read beyond the configured window,
    # even when ClickHouse still has some parts from an older period.
    oldest = now.date() - timedelta(days=retention - 1)
    compare = start - (end - start) >= oldest
    if start < oldest:
        metrics = {
            "enabled": True,
            "views": 0,
            "previous_views": 0,
            "sources": [],
            "declines": [],
            "gaps": [],
            "funnel": [],
        }
        updates, translations = [], []
    else:
        metrics = await analytics._report(metrics_sync, start, end, compare)
        if not metrics["enabled"]:
            return metrics
        updates, translations = await editorial(session, metrics, now.date())
    report = {
        **{
            key: metrics[key]
            for key in (
                "enabled",
                "views",
                "previous_views",
                "sources",
                "declines",
                "gaps",
                "funnel",
            )
        },
        "start": start.isoformat(),
        "end": (end - timedelta(days=1)).isoformat(),
        "generated_at": now.isoformat(),
        "history": "expired" if start < oldest else "full" if compare else "current",
        "archived": False,
        "form_warnings": metrics.get("form_warnings", []),
        "updates": updates,
        "translations": translations,
    }
    report["recommendations"] = recommend(report)
    return report
