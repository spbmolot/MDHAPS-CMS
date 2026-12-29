"""Bounded, localized choices and authoritative snapshots for public forms."""

import json
from typing import Any

from fastapi import HTTPException
from sqlalchemy import Select, and_, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.core_models import Content
from app.db.form_models import Form
from app.db.models.translation import ContentTranslation, Locale
from app.schemas.forms import MAX_OFFER_TOKEN, CatalogPage, Submission
from app.services import form_offers
from app.services.editor_search import title_match
from app.services.studio import localized_fields, minimum_weeks

TYPES = {"service", "specialist"}
LIMIT = 50
Choice = dict[str, Any]


def _cursor(cursor: str | None) -> tuple[str, str | None]:
    if not cursor:
        return "", None
    try:
        value = json.loads(cursor)
        if (
            isinstance(value, list)
            and len(value) == 2
            and value[0]
            and all(isinstance(v, str) and len(v) <= 255 and "\0" not in v for v in value)
        ):
            for slug in value:
                slug.encode("utf-8")  # Reject unpaired surrogates before binding SQL parameters.
            return value[0], value[1]
    except (ValueError, RecursionError):
        pass
    raise HTTPException(422, {"code": "invalid_cursor"})


def _visible(offer: Choice) -> tuple[str, str]:
    return offer["title"], offer["duration"]


def _choice(
    kind: str, locale: str, row: Any, form: Form | None, previous: str | None = None
) -> Choice:
    slug, source, translation, uid, version, translated_version = row
    fields = localized_fields(kind, source, translation, locale)
    title = str(fields.get("title") or slug)[:200]
    option: Choice = {"value": slug, "label": {locale: title}}
    if form:
        duration = fields.get("duration") if kind == "service" else None
        snapshot: Choice = {
            "content_id": uid,
            "slug": slug,
            "title": title,
            "duration": duration if isinstance(duration, str) else "",
            "version": version,
            "translation_version": translated_version,
        }
        if kind == "service" and (weeks := minimum_weeks(source)) is not None:
            snapshot["minimum_weeks"] = weeks
        prior = form_offers.read(previous, form, locale) if previous else None
        if (
            prior
            and prior["content_id"] == uid
            and prior["slug"] == slug
            and _visible(prior) != _visible(snapshot)
        ):
            snapshot["token"] = form_offers.sign(form, locale, snapshot, previous)
            snapshot["previous"] = {**prior, "token": previous}
        else:
            snapshot["token"] = form_offers.sign(form, locale, snapshot)
        # Reserve space for the signed comparison on a subsequent conflict.
        # A very long free-text duration must never be silently shortened.
        if len(snapshot["token"]) > MAX_OFFER_TOKEN - 128:
            return {**option, "unavailable": True}
        option["offer"] = snapshot
    if kind == "service" and isinstance(source.get("specialist"), str):
        option["specialist"] = source["specialist"]
    return option


def _query(kind: str, language: str) -> Select[Any]:
    locale_id = (
        select(Locale.id)
        .where(Locale.code == language, Locale.is_active.is_(True))
        .scalar_subquery()
    )
    return (
        select(
            Content.slug,
            Content.fields,
            ContentTranslation.fields,
            Content.id,
            Content.version,
            ContentTranslation.version,
        )
        .outerjoin(
            ContentTranslation,
            and_(
                ContentTranslation.content_id == Content.id,
                ContentTranslation.locale_id == locale_id,
                ContentTranslation.status == "published",
            ),
        )
        .where(Content.status == "published", Content.content_type_id == kind)
    )


async def page(
    session: AsyncSession,
    language: str,
    kind: str,
    *,
    form: Form | None = None,
    q: str = "",
    cursor: str | None = None,
    selected: str | None = None,
    previous: str | None = None,
    exact: bool = False,
) -> CatalogPage:
    """Pin a deep link once, retaining the rest of the ordered page for keyset pagination."""
    if selected and "\0" in selected:
        raise HTTPException(422, {"code": "invalid_selection"})
    query = _query(kind, language)
    after, pinned = _cursor(cursor)
    if after:
        query = query.where(Content.slug > after)
        if pinned:
            query = query.where(Content.slug != pinned)
    if exact:
        query = query.where(Content.slug == selected)
    if term := q.strip():
        label = func.coalesce(
            func.nullif(ContentTranslation.fields["title"].as_string(), ""),
            func.nullif(Content.fields["title"].as_string(), ""),
            Content.slug,
        )
        query = query.where(await title_match(session, term, label, Content.slug))
    rows = list((await session.execute(query.order_by(Content.slug).limit(LIMIT + 1))).all())
    if (
        not exact
        and not q.strip()
        and not after
        and selected
        and not any(row[0] == selected for row in rows[:LIMIT])
    ):
        row = (await session.execute(query.where(Content.slug == selected))).first()
        if row:
            rows.insert(0, row)
            pinned = selected
    more = len(rows) > LIMIT
    shown = rows[:LIMIT]
    options = [
        _choice(kind, language, row, form, previous if row[0] == selected else None)
        for row in shown
    ]
    if kind == "service":
        ids = {o["specialist"] for o in options if o.get("specialist")}
        specialists = (
            set(
                await session.scalars(
                    select(Content.slug).where(
                        Content.content_type_id == "specialist",
                        Content.status == "published",
                        Content.slug.in_(ids),
                    )
                )
            )
            if ids
            else set()
        )
        for option in options:
            if option.get("specialist") not in specialists:
                option.pop("specialist", None)
    return CatalogPage(
        options=options,
        has_more=more,
        next_cursor=json.dumps(
            [shown[-1][0], pinned or ""], ensure_ascii=False, separators=(",", ":")
        )
        if more
        else None,
    )


async def fields_for(
    session: AsyncSession,
    form: Form,
    language: str,
    *,
    previous: str | None = None,
    service: str | None = None,
    specialist: str | None = None,
) -> list[Choice]:
    kinds = {f["type"] for f in form.fields}
    if not kinds & TYPES:
        return list(form.fields)
    old = form_offers.read(previous, form, language) if previous else None
    requested = {"service": service or (old["slug"] if old else None), "specialist": specialist}
    paging: dict[str, Choice] = {}
    for kind in ("service", "specialist"):
        if kind not in kinds:
            continue
        options = await page(
            session,
            language,
            kind,
            form=form,
            selected=requested[kind],
            previous=previous if kind == "service" else None,
        )
        paging[kind] = options.model_dump()
        choice = next((o for o in options.options if o["value"] == requested[kind]), None)
        if choice and not choice.get("unavailable"):
            paging[kind]["selected"] = choice["value"]
            if kind == "service" and not specialist:
                requested["specialist"] = choice.get("specialist")
    return [{**f, **paging.get(f["type"], {})} for f in form.fields]


async def selected_fields(session: AsyncSession, form: Form, data: Submission) -> list[Choice]:
    """Read only chosen rows. A concurrent edit cannot slip between validation and commit."""
    keys = {
        (f["type"], data.values.get(f["key"], "").strip())
        for f in form.fields
        if f["type"] in TYPES
    }
    keys = {(k, v) for k, v in keys if v and len(v) <= 255}
    choices: dict[tuple[str, str], Choice] = {}
    if keys:
        # On SQLite consume() already holds the write transaction. Lock the source before
        # the translation on PostgreSQL, including when the translation doesn't exist yet.
        sources = (
            await session.execute(
                select(
                    Content.content_type_id,
                    Content.slug,
                    Content.id,
                    Content.fields,
                    Content.version,
                )
                .where(
                    Content.status == "published",
                    tuple_(Content.content_type_id, Content.slug).in_(keys),
                )
                .order_by(Content.id)
                .with_for_update()
            )
        ).all()
        # Include inactive and draft rows in the locks so a concurrent activation
        # or publication cannot change the fallback label mid-submission.
        locale = (
            await session.execute(
                select(Locale.id, Locale.is_active)
                .where(Locale.code == data.locale)
                .with_for_update(read=True)
            )
        ).one_or_none()
        translations = {}
        if locale and locale.is_active and sources:
            translations = {
                uid: (fields, version)
                for uid, fields, version, status in await session.execute(
                    select(
                        ContentTranslation.content_id,
                        ContentTranslation.fields,
                        ContentTranslation.version,
                        ContentTranslation.status,
                    )
                    .where(
                        ContentTranslation.content_id.in_([s[2] for s in sources]),
                        ContentTranslation.locale_id == locale.id,
                    )
                    .order_by(ContentTranslation.content_id)
                    .with_for_update(read=True)
                )
                if status == "published"
            }
        for kind, slug, uid, fields, version in sources:
            tr, tr_version = translations.get(uid, (None, None))
            choice = _choice(kind, data.locale, (slug, fields, tr, uid, version, tr_version), form)
            if not choice.get("unavailable"):
                choices[kind, slug] = choice
    result = []
    for field in form.fields:
        if field["type"] not in TYPES:
            result.append(field)
            continue
        key = (field["type"], data.values.get(field["key"], "").strip())
        result.append({**field, "options": [choices[key]] if key in choices else []})
    return result


def agreed_field(form: Form, data: Submission, field: Choice, selected: Choice) -> Choice:
    """Compare what the visitor saw with the published terms. Never store a token in a lead."""
    selected.pop("specialist", None)
    current = dict(selected.pop("offer"))
    current.pop("token")
    key = field["key"]
    claim = data.offers.get(key)

    def conflict(**detail: Any) -> HTTPException:
        return HTTPException(409, {"code": "offer_changed", "field": key, **detail})

    if not claim:
        # Legacy clients without an offer can still submit an answer. Never attribute
        # unseen terms to them. The v2 catalogue requires every selected snapshot.
        if data.catalog_version == 2 or (current["duration"] and "offers" in data.model_fields_set):
            raise conflict()
        return field

    decoded = form_offers.claim(claim.current, form, data.locale)
    if not decoded:
        raise conflict()
    shown, comparison = decoded
    if shown["content_id"] != current["content_id"] or shown["slug"] != current["slug"]:
        raise conflict()
    if _visible(current) != _visible(shown):
        changed = {
            **current,
            "token": form_offers.sign(form, data.locale, current, claim.current),
            "previous": {**shown, "token": claim.current},
        }
        raise conflict(option={**selected, "offer": changed})
    if comparison and (not claim.previous or form_offers.reference(claim.previous) != comparison):
        raise conflict()
    if claim.previous:
        previous = form_offers.read(claim.previous, form, data.locale)
        if (
            not previous
            or previous["content_id"] != current["content_id"]
            or previous["slug"] != current["slug"]
        ):
            raise conflict()
        if not claim.confirmed:
            raise conflict(
                option={
                    **selected,
                    "offer": {
                        **shown,
                        "token": claim.current,
                        "previous": {**previous, "token": claim.previous},
                    },
                }
            )
        shown["previous"] = previous
    return {**field, "offer": shown}
