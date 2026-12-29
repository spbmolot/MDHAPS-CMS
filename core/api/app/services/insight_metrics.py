"""Period comparisons and form cohorts for the editorial analytics report."""

from datetime import date
from typing import Any

from clickhouse_connect.driver.client import Client

from app.core.analytics import _rows


def _forms(
    client: Client, db: str, period: dict[str, date]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Count anonymously by opening date, form revision and language.

    A valid attempt lasts 30 minutes. Read the beginning of the next day to
    include late submissions, and only look back for matching opens if retention
    permits it. Count unpaired events separately instead of inventing visits.
    Replayed ClickHouse batches cannot inflate the number of attempts.
    """
    rows = _rows(
        client,
        f"""
        WITH toDateTime({{start:Date}}, 'UTC') AS first,
             toDateTime({{end:Date}}, 'UTC') AS last,
             attempts AS (
            SELECT slug, version, locale, attempt,
                   minIf(timestamp, event = 'open') AS opened,
                   countIf(event = 'open') > 0 AS tracked,
                   argMinIf(source, (timestamp, source), event = 'open') AS origin,
                   argMaxIf(field, (timestamp, field), event = 'field') AS last_field,
                   max(event = 'submit') AS sent,
                   NOT sent AND opened + INTERVAL 30 MINUTE > now64(3, 'UTC') AS active
            FROM {db}.form_events
            WHERE date >= toDate(first - INTERVAL {{lookback:UInt8}} MINUTE)
              AND date <= {{end:Date}}
              AND timestamp >= first - INTERVAL {{lookback:UInt8}} MINUTE
              AND timestamp < last + INTERVAL 30 MINUTE
              AND attempt != ''
            GROUP BY slug, version, locale, attempt
            HAVING (tracked AND opened >= first AND opened < last)
                OR (NOT tracked AND countIf(timestamp >= first AND timestamp < last) > 0)
        )
        SELECT grouping(slug) + 2 * grouping(origin) AS bucket, origin, slug, version, locale,
               countIf(tracked) AS opens,
               countIf(tracked AND (sent OR last_field != '')) AS started,
               countIf(tracked AND sent) AS submits, countIf(tracked AND active) AS pending,
               countIf(tracked AND NOT sent AND NOT active) AS abandoned,
               countIf(NOT tracked) AS unmatched,
               countIf(locale = '') AS unknown_locale,
               sumMapIf([last_field], [toUInt64(1)],
                        tracked AND NOT active AND NOT sent AND last_field != '') AS stops
        FROM attempts
        GROUP BY GROUPING SETS ((origin), (slug, version, locale), ())
        HAVING bucket != 1 OR opens > 0
        ORDER BY bucket, if(bucket = 2, opens, submits) DESC, opens DESC, origin, slug, version DESC, locale
        LIMIT 31 BY bucket
        """,
        {**period, "lookback": 30 if period["prior"] < period["start"] else 0},
    )
    sources = []
    funnel = []
    warnings = []
    for row in rows:
        bucket = row.pop("bucket")
        if bucket == 3:
            for key in ("unmatched", "unknown_locale", "pending"):
                if row[key]:
                    warnings.append(key)
            continue
        if bucket == 1:
            sources.append(
                {"path": row["origin"], "opens": row["opens"], "submits": row["submits"]}
            )
            continue
        row.pop("origin")
        row.pop("unknown_locale")
        row["incomplete"] = bool(row["pending"] or row["unmatched"] or not row["locale"])
        fields, counts = row.pop("stops")
        row["fields"] = [
            {"field": field, "stops": stops}
            for field, stops in sorted(zip(fields, counts, strict=True), key=lambda item: -item[1])
        ]
        funnel.append(row)
    if not funnel:
        warnings.append("missing")
    if len(funnel) > 30:
        warnings.append("truncated")
    return sources[:20], funnel[:30], warnings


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
    sources, funnel, warnings = _forms(client, db, period)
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
        "form_warnings": warnings,
    }
