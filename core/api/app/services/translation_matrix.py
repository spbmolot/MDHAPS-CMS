"""Compact, process-local translation status index maintained by the catalogue journal."""
import asyncio
from bisect import bisect_left, insort
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import chain, islice
from typing import Literal, get_args
from weakref import WeakKeyDictionary

from sqlalchemy import JSON, func, select, text, type_coerce
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetimes import normalize_datetime_to_utc
from app.db.catalog_changes import Watermark, changes_since
from app.db.core_models import Content
from app.db.models.translation import Locale
from app.services.translation_state import shared_schema, translation_cells

State = Literal["missing", "unknown", "stale", "draft", "review", "published"]
STATES = {name: name for name in get_args(State)}
# Indexes hold no bodies or translation values. Field comparison, including
# the handling of missing snapshots, always uses the shared SQL expression.
Key = tuple[timedelta, str]
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
BATCH = 400


@dataclass(order=True, slots=True)
class Entry:
    key: Key
    kind: str
    search: str
    states: tuple[State | None, ...]


@dataclass
class Counts:
    cells: Counter = field(default_factory=Counter)
    sources: Counter = field(default_factory=Counter)
    languages: list[Counter] = field(default_factory=list)

    def add(self, entry: Entry, delta: int) -> None:
        # The default locale need not have a translation. That is an absent
        # cell, distinct from the "missing" state of another language.
        if not self.languages:
            self.languages = [Counter() for _ in entry.states]
        for counts, value in zip(self.languages, entry.states, strict=True):
            if value is not None:
                counts[value] += delta
                self.cells[value] += delta
        unique = set(entry.states)
        unique.discard(None)
        if unique:
            self.sources[None] += delta
            for state in unique:
                self.sources[state] += delta


@dataclass
class Index:
    revision: Watermark
    languages: tuple
    shared: dict = field(default_factory=dict)
    entries: dict[str, Entry] = field(default_factory=dict)
    order: list[Entry] = field(default_factory=list)
    kinds: Counter = field(default_factory=Counter)
    counts: Counts = field(default_factory=Counts)

    def apply(self, updated: dict[str, Entry], changed: set[str] | None) -> None:
        if changed:
            for key in changed:
                previous = self.entries.pop(key, None)
                if previous is not None:
                    self.order.pop(bisect_left(self.order, previous))
                    self.counts.add(previous, -1)
                    self.kinds[previous.kind] -= 1
                    if not self.kinds[previous.kind]:
                        del self.kinds[previous.kind]
        for key, entry in updated.items():
            self.entries[key] = entry
            self.counts.add(entry, 1)
            self.kinds[entry.kind] += 1
            if changed:
                insort(self.order, entry)
        if changed is None:
            self.order = sorted(updated.values(), key=lambda entry: entry.key)

    def page(self, query, kind, content_id, locale, state, offset, limit):
        columns = [code for _, code, _ in self.languages]
        if locale and locale not in columns:
            return 0, dict.fromkeys(STATES, 0), []
        column = columns.index(locale) if locale else None
        term = query.strip().casefold()
        if kind and kind not in self.kinds:
            return 0, dict.fromkeys(STATES, 0), []

        if column is None:
            cells = self.counts.cells
            total = self.counts.sources[state]
        else:
            values = self.counts.languages
            cells = values[column] if values else Counter()
            total = cells[state] if state else sum(cells.values())

        rows = self.order
        if content_id:
            rows = [self.entries[content_id]] if content_id in self.entries else []
        if term or (kind and len(self.kinds) > 1):
            rows = [e for e in rows if (not kind or e.kind == kind) and term in e.search]

        def visible(entry):
            if column is None:
                return state in entry.states if state else any(entry.states)
            value = entry.states[column]
            return value == state if state else value is not None

        stop = offset + limit
        if len(rows) != len(self.order):
            # Filter counters by query, type and language *before* state.
            cells = Counter(
                chain.from_iterable(e.states for e in rows)
                if column is None
                else (e.states[column] for e in rows)
            )
            rows = [e for e in rows if visible(e)]
            total = len(rows)
            selected = rows[offset:stop]
        elif total == len(rows):
            selected = rows[offset:stop]
        elif offset >= total:
            selected = []
        else:
            selected = islice(filter(visible, rows), offset, stop)
        return total, {key: cells[key] for key in STATES}, [e.key[1] for e in selected]


@dataclass
class Cache:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    index: Index | None = None


_caches: WeakKeyDictionary = WeakKeyDictionary()


def _decode(rows, codes: list[str], entries: dict[str, Entry]) -> None:
    for row in rows:
        states = row.states or {}
        entries[row.id] = Entry(
            (EPOCH - normalize_datetime_to_utc(row.updated_at), row.id),
            row.content_type_id,
            str(row.title or "").casefold() + "\0" + row.slug.casefold(),
            tuple(STATES.get(states.get(code)) for code in codes),
        )


async def load_entries(
    session: AsyncSession, codes: list[str], changed: set[str] | None
) -> dict[str, Entry]:
    cells = await translation_cells(session)
    aggregate = (
        func.json_group_object
        if session.get_bind().dialect.name == "sqlite"
        else func.json_object_agg
    )
    columns = cells.selected_columns
    values = cells.with_only_columns(
        columns.content_id,
        type_coerce(aggregate(columns.code, columns.state), JSON).label("states"),
    ).group_by(columns.content_id)
    source = select(
        Content.id,
        Content.updated_at,
        Content.content_type_id,
        Content.slug,
        Content.fields["title"].as_string().label("title"),
    )
    if changed is not None:
        values = values.where(Content.id.in_(changed))
        source = source.where(Content.id.in_(changed))
    grouped = values.subquery()
    query = source.add_columns(grouped.c.states).outerjoin(
        grouped, grouped.c.content_id == Content.id
    )
    entries = {}
    if changed is not None:
        _decode(await session.execute(query), codes, entries)
    else:
        cursor = await session.stream(query.execution_options(yield_per=BATCH))
        try:
            async for batch in cursor.partitions(BATCH):
                await asyncio.to_thread(_decode, batch, codes, entries)
        finally:
            await cursor.close()
    return entries


async def lookup(session: AsyncSession, query, kind, content_id, locale, state, page, page_size):
    cache = _caches.setdefault(session.get_bind(), Cache())
    # Authentication may have touched APIKey.last_used_at. End that transaction
    # before waiting for a cold scan so waiting editors don't occupy the pool.
    if session.in_transaction():
        await session.commit()
    async with cache.lock:
        # The watermark, active locales, aggregates and the final detail query
        # must see the same snapshot even if another editor commits in between.
        if session.get_bind().dialect.name == "postgresql":
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        else:
            await session.execute(text("BEGIN"))
        locales = list(
            await session.scalars(
                select(Locale)
                .where(Locale.is_active)
                .order_by(Locale.is_default.desc(), Locale.name, Locale.code)
            )
        )
        languages = tuple((x.id, x.code, x.is_default) for x in locales)
        index = cache.index
        shared = await shared_schema(session)
        if index and (index.languages != languages or index.shared != shared):
            index = None
        revision, changed = await changes_since(session, index.revision if index else None)
        codes = [x.code for x in locales]
        if index is None or revision.high < index.revision.high or len(changed) > BATCH:
            entries = await load_entries(session, codes, None)
            index = Index(revision, languages, shared=shared)
            await asyncio.to_thread(index.apply, entries, None)
            cache.index = index
        elif changed:
            entries = await load_entries(session, codes, changed)
            index.apply(entries, changed)
        index.revision = revision
        default = next((x for x in locales if x.is_default), None)
        targets = [
            x
            for i, x in enumerate(locales)
            if not x.is_default
            or (index.counts.languages and sum(index.counts.languages[i].values()))
        ]
        total, counts, ids = index.page(
            query, kind, content_id, locale, state, (page - 1) * page_size, page_size
        )
        return targets, default, sorted(index.kinds), total, counts, ids
