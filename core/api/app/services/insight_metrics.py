"""Period comparisons and form cohorts for the editorial analytics report."""

from datetime import date
from typing import Any

from clickhouse_connect.driver.client import Client

from app.core.analytics import _rows


def _forms(client: Client, db: str, period: dict[str, date]) -> tuple[list[dict], list[dict]]:
    """Count the same attempts in both the acquisition and the drop-off report.

    The cohort is defined by opening time. An opening just before midnight
    can still convert up to 30 minutes into the next reporting period. Events
    without an opening cannot be attributed. Grouping by attempt also makes
    retries of the same ClickHouse insert harmless for these counts.
    """
    rows = _rows(
        client,
        f"""
        WITH attempts AS (
            SELECT slug, version, attempt,
                   minIf(timestamp, event = 'open') AS opened,
                   argMinIf(source, (timestamp, source), event = 'open') AS origin,
                   argMaxIf(field, (timestamp, field), event = 'field') AS last_field,
                   max(event = 'submit') AS sent,
                   NOT sent AND opened + INTERVAL 30 MINUTE > now64(3, 'UTC') AS active
            FROM {db}.form_events
            WHERE date >= {{start:Date}} AND date <= {{end:Date}}
              AND timestamp < toDateTime({{end:Date}}, 'UTC') + INTERVAL 30 MINUTE
              AND attempt != ''
            GROUP BY slug, version, attempt
            HAVING countIf(event = 'open') > 0 AND opened < toDateTime({{end:Date}}, 'UTC')
        )
        SELECT grouping(origin) AS by_form, origin, slug, version,
               count() AS opens, countIf(sent OR last_field != '') AS started,
               countIf(sent) AS submits, countIf(active) AS pending,
               sumMapIf([last_field], [toUInt64(1)],
                        NOT active AND NOT sent AND last_field != '') AS stops
        FROM attempts
        GROUP BY GROUPING SETS ((origin), (slug, version))
        ORDER BY by_form, if(by_form = 1, opens, submits) DESC, opens DESC, origin, slug, version DESC
        LIMIT 30 BY by_form
        """,
        period,
    )
    sources = []
    funnel = []
    for row in rows:
        if not row.pop("by_form"):
            sources.append(
                {"path": row["origin"], "opens": row["opens"], "submits": row["submits"]}
            )
            continue
        row.pop("origin")
        fields, counts = row.pop("stops")
        row["fields"] = [
            {"field": field, "stops": stops}
            for field, stops in sorted(zip(fields, counts, strict=True), key=lambda item: -item[1])
        ]
        funnel.append(row)
    return sources[:20], funnel


def metrics_sync(
    client: Client, db: str, start: date, end: date, compare: bool = True
) -> dict[str, Any]:
    """Aggregate UTC [start, end) against the immediately preceding equal interval.

    Called through analytics._report, which validates the database identifier,
    flushes buffered events and serializes all uses of the ClickHouse client.
    """
    period = {"prior": start - (end - start) if compare else start, "start": start, "end": end}
    counts = "countIf(date >= {start:Date}) AS views, countIf(date < {start:Date}) AS previous"
    both = "date >= {prior:Date} AND date < {end:Date}"
    [totals] = _rows(client, f"SELECT {counts} FROM {db}.page_views WHERE {both}", period)
    by_path = f"""
        SELECT path, argMax(title, (timestamp, title)) AS title, {counts}
        FROM {db}.page_views WHERE {both}
        GROUP BY path
    """
    pages = _rows(client, by_path + "HAVING views > 0 ORDER BY views DESC, path LIMIT 500", period)
    # Compute declines before limiting popular pages. This also catches pages
    # that disappeared entirely, including pages outside the current top 500.
    declines = _rows(
        client,
        by_path
        + """
        HAVING previous >= 10 AND 4 * views <= 3 * previous
        ORDER BY previous - views DESC, previous DESC, path LIMIT 15
        """,
        period,
    )
    demand = _rows(
        client,
        f"""
        SELECT path, locale, count() AS views
        FROM {db}.page_views WHERE date >= {{start:Date}} AND date < {{end:Date}}
        GROUP BY path, locale
        ORDER BY views DESC, path, locale LIMIT 500
        """,
        period,
    )
    gaps = _rows(
        client,
        f"""
        SELECT lowerUTF8(trimBoth(replaceRegexpAll(query, '[[:space:]]+', ' '))) AS phrase,
               locale, count() AS searches
        FROM {db}.search_queries
        WHERE date >= {{start:Date}} AND date < {{end:Date}} AND results = 0
        GROUP BY phrase, locale
        HAVING phrase != ''
        ORDER BY searches DESC, phrase, locale LIMIT 20
        """,
        period,
    )
    sources, funnel = _forms(client, db, period)
    # Older collectors could accept NUL in search terms and page titles. PostgreSQL
    # JSONB cannot represent it, so sanitize these strings before archiving a week.
    for row in declines:
        for key in ("path", "title"):
            row[key] = row[key].replace("\x00", "")
    for row in gaps:
        row["phrase"] = row["phrase"].replace("\x00", "")
    return {
        "enabled": True,
        "views": totals["views"],
        "previous_views": totals["previous"],
        "pages": pages,
        "declines": declines,
        "demand": demand,
        "gaps": [{"query": row.pop("phrase"), **row} for row in gaps],
        "sources": sources,
        "funnel": funnel,
    }
