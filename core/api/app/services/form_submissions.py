"""Validation and short-lived anti-abuse state shared across API workers."""

import hashlib
import hmac
import io
import re
import secrets
from collections import OrderedDict
from datetime import timedelta

from fastapi import HTTPException, Request
from multipart.exceptions import MultipartParseError
from PIL import Image
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.core_models import Content
from app.db.form_models import Form, FormChallenge, FormRate, LeadFile
from app.db.models.translation import ContentTranslation, Locale
from app.schemas.forms import FieldFocus, Submission, View
from app.services import form_offers
from app.services.studio import localized_fields

MAX_REQUEST = 11 * 1024 * 1024
MAX_FILE = 5 * 1024 * 1024
EMAIL = TypeAdapter(EmailStr)
TYPES = {"service", "specialist"}
# Per-worker, bounded guard for optional telemetry. A read-only lookup avoids a
# write lock on the lead database for every focus change. Only issued challenges
# can occupy a slot. Aggregate reports count unique attempts, not these hits.
_focus_limits: OrderedDict[str, int] = OrderedDict()


def issue(status: int, code: str, **detail: str) -> HTTPException:
    return HTTPException(status, {"code": code, **detail})


async def throttle(session: AsyncSession, request: Request, form_id: str, *, submit: bool) -> None:
    """One atomic limit per form, IP and minute, including failed attempts and loopback.

    Uvicorn supplies the trusted client address. A dedicated short transaction
    releases the database connection before reading any potentially slow upload.
    """
    now = utc_now()
    minute = int(now.timestamp() // 60)
    address = request.client.host if request.client else "unknown"
    value = f"forms:{form_id}:{submit}:{minute}:{address}"
    bucket = hmac.digest(get_settings().secret_key.encode(), value.encode(), "sha256").hex()
    limit = 10 if submit else 60
    insert = pg_insert if session.get_bind().dialect.name == "postgresql" else sqlite_insert
    hit = insert(FormRate).values(bucket=bucket, minute=minute, attempts=1)
    result = await session.scalar(
        hit.on_conflict_do_update(
            index_elements=[FormRate.bucket],
            set_={"attempts": FormRate.attempts + 1},
            where=FormRate.attempts < limit,
        ).returning(FormRate.attempts)
    )
    if result is None:
        raise HTTPException(429, "Too many requests", headers={"Retry-After": str(60 - now.second)})
    if result == 1:
        await session.execute(delete(FormRate).where(FormRate.minute < minute - 1))
        await session.execute(delete(FormChallenge).where(FormChallenge.expires_at <= now))
    await session.commit()


async def challenge(session: AsyncSession, form_id: str, view: View, *, track: bool = False) -> str:
    # Counting a view must not advance the definition version or its edit timestamp.
    saved = await session.scalar(
        update(Form)
        .where(Form.id == form_id, Form.version == view.version, Form.published.is_(True))
        .values(views=Form.views + 1, updated_at=Form.updated_at)
        .returning(Form.id)
    )
    if not saved:
        raise issue(409, "version_conflict")
    # The prefix is covered by the digest, so even across workers a private
    # attempt cannot be opted in retroactively. Old tokens are private too.
    token = ("a." if track else "") + secrets.token_urlsafe(32)
    session.add(
        FormChallenge(
            digest=hashlib.sha256(token.encode()).hexdigest(),
            form_id=form_id,
            version=view.version,
            locale=view.locale,
            expires_at=utc_now() + timedelta(minutes=30),
        )
    )
    return token


async def focus(session: AsyncSession, slug: str, data: FieldFocus) -> View | None:
    digest = hashlib.sha256(data.token.encode()).hexdigest()
    if _focus_limits.get(digest, 0) >= 64:
        return None
    row = (
        await session.execute(
            select(FormChallenge.locale, FormChallenge.version, Form.fields)
            .join(Form, Form.id == FormChallenge.form_id)
            .where(
                FormChallenge.digest == digest,
                FormChallenge.expires_at > utc_now(),
                FormChallenge.version == Form.version,
                Form.published.is_(True),
                Form.slug == slug,
            )
        )
    ).first()
    if not row or not any(item["key"] == data.field for item in row.fields):
        return None
    count = _focus_limits.get(digest, 0)
    if count >= 64:
        return None
    _focus_limits[digest] = count + 1
    _focus_limits.move_to_end(digest)
    if len(_focus_limits) > 8192:
        _focus_limits.popitem(last=False)
    return View(locale=row.locale, version=row.version)


async def consume(session: AsyncSession, form_id: str, data: Submission) -> Form:
    # Delete and lead insertion are in the same transaction. Validation failures
    # roll back the delete. A replay cannot succeed, even after lead erasure.
    used = await session.scalar(
        delete(FormChallenge)
        .where(
            FormChallenge.digest == hashlib.sha256(data.token.encode()).hexdigest(),
            FormChallenge.form_id == form_id,
            FormChallenge.version == data.version,
            FormChallenge.locale == data.locale,
            FormChallenge.expires_at > utc_now(),
        )
        .returning(FormChallenge.digest)
    )
    if not used:
        raise issue(409, "token_expired")
    form = await session.scalar(
        select(Form)
        .filter_by(id=form_id)
        .with_for_update(read=True)
        .execution_options(populate_existing=True)
    )
    if not form or not form.published or form.version != data.version:
        raise issue(409, "version_conflict")
    return form


async def catalog_options(
    session: AsyncSession,
    language: str,
    types: set[str],
    *,
    form: Form | None = None,
    previous: str | None = None,
    submitting: bool = False,
    service_slug: str | None = None,
) -> dict[str, list[dict]]:
    """Build choices from published content and published translations only."""
    locale_id = (
        select(Locale.id)
        .where(Locale.code == language, Locale.is_active.is_(True))
        .scalar_subquery()
    )
    query = (
        select(
            Content.content_type_id,
            Content.slug,
            Content.fields,
            ContentTranslation.fields,
            Content.id,
            Content.version,
            ContentTranslation.version,
        )
        .outerjoin(
            ContentTranslation,
            (ContentTranslation.content_id == Content.id)
            & (ContentTranslation.status == "published")
            & (ContentTranslation.locale_id == locale_id),
        )
        .where(Content.status == "published", Content.content_type_id.in_(types))
        .order_by(Content.slug)
    )
    if service_slug is not None:
        query = query.where(Content.slug == service_slug)
    rows = await session.execute(query)
    options = {kind: [] for kind in TYPES}
    specialists = set()
    prior = form_offers.read(previous, form, language) if previous and form else None
    for kind, slug, source, translation, content_id, version, translated_version in rows:
        fields = localized_fields(kind, source, translation, language)
        title = str(fields.get("title") or slug)[:200]
        option = {"value": slug, "label": {language: title}}
        if kind == "service" and form:
            duration = fields.get("duration")
            if submitting:
                # Used for validation only. A slug may have been reused by another service.
                option["_id"] = content_id
                option["_has_duration"] = isinstance(duration, str) and bool(duration)
            elif isinstance(duration, str) and duration:
                snapshot = {
                    "content_id": content_id,
                    "slug": slug,
                    "title": title,
                    "duration": duration,
                    "version": version,
                    "translation_version": translated_version,
                }
                offer = {**snapshot, "token": form_offers.sign(form, language, snapshot)}
                if (
                    prior
                    and prior["content_id"] == content_id
                    and prior["slug"] == slug
                    and prior != snapshot
                ):
                    offer["previous"] = {**prior, "token": previous}
                option["offer"] = offer
        if kind == "specialist":
            specialists.add(slug)
        elif isinstance(source.get("specialist"), str):
            option["specialist"] = source["specialist"]
        options[kind].append(option)
    for option in options["service"]:
        if option.get("specialist") not in specialists:
            option.pop("specialist", None)
    return options


async def fields_for(
    session: AsyncSession,
    form: Form,
    language: str,
    *,
    previous: str | None = None,
    submitting: bool = False,
) -> list[dict]:
    types = {item["type"] for item in form.fields} & TYPES
    if not types:
        return form.fields
    options = await catalog_options(
        session, language, types, form=form, previous=previous, submitting=submitting
    )
    return [
        {**item, "options": options[item["type"]]} if item["type"] in types else item
        for item in form.fields
    ]


class BodyTooLarge(MultiPartException):
    pass


async def multipart(request: Request) -> tuple[Submission, dict[str, LeadFile]]:
    # Do not rely on Content-Length. In particular, bound chunked uploads before
    # Starlette can buffer arbitrary fields or spool oversized files to disk.
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        != "multipart/form-data"
    ):
        raise issue(422, "invalid_submission")

    async def limited():
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_REQUEST:
                raise BodyTooLarge("Body too large")
            yield chunk

    try:
        form = await MultiPartParser(request.headers, limited(), max_fields=1, max_files=2).parse()
    except BodyTooLarge:
        raise issue(413, "too_large") from None
    except (MultiPartException, MultipartParseError, KeyError, ValueError, LookupError):
        raise issue(422, "invalid_submission") from None
    try:
        raw = form.get("payload")
        if not isinstance(raw, str) or len(form) != len(form.multi_items()):
            raise issue(422, "invalid_submission")
        if len(raw.encode()) > 1024 * 1024:
            raise issue(413, "too_large")
        try:
            data = Submission.model_validate_json(raw)
        except ValidationError:
            # Do not reflect submitted data in validation errors.
            raise issue(422, "invalid_submission") from None
        if data.website:
            raise issue(429, "spam")
        if not data.consent:
            raise issue(422, "consent_required")
        files = {}
        for name, item in form.items():
            if name == "payload":
                continue
            if not name.startswith("file_") or not isinstance(item, UploadFile):
                raise issue(422, "invalid_submission")
            key = name[5:]
            if item.size is not None and item.size > MAX_FILE:
                raise issue(413, "too_large")
            content = await item.read(MAX_FILE + 1)
            if len(content) > MAX_FILE:
                raise issue(413, "too_large")
            files[key] = LeadFile(
                key=key, name=item.filename or "", size=len(content), data=content
            )
        return data, files
    finally:
        await form.close()


def valid_attachment(file: LeadFile) -> bool:
    name, data = file.name, file.data
    if not name.isprintable() or not 1 <= len(name) <= 160 or re.search(r'[/\\:*?"<>|]', name):
        return False
    ext = name.lower().rsplit(".", 1)[-1]
    if "." not in name or name.startswith("."):
        return False
    if ext == "pdf":
        return data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")
    kind = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG"}.get(ext)
    if not kind:
        return False
    try:
        with Image.open(io.BytesIO(data), formats=[kind]) as picture:
            if picture.width * picture.height > 25_000_000:
                return False
            picture.verify()
        return kind != "JPEG" or data.rstrip().endswith(b"\xff\xd9")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return False


def valid_value(field: dict, value: str) -> bool:
    kind = field["type"]
    if kind == "checkbox":
        return value == "true" or (not field["required"] and value == "false")
    if not value:
        return not field["required"]
    if kind in {"select", "service", "specialist"}:
        return any(choice["value"] == value for choice in field["options"])
    if kind == "tel":
        return (
            bool(re.fullmatch(r"[0-9 ()+.-]{6,40}", value))
            and sum(ch.isdigit() for ch in value) >= 6
        )
    if kind == "email":
        try:
            return len(value) <= 254 and EMAIL.validate_python(value).casefold() == value.casefold()
        except ValidationError:
            return False
    return len(value) <= (5000 if kind == "textarea" else 500)


def _service_field(form: Form, data: Submission, field: dict, selected: dict) -> dict:
    """Validate against the live service, but keep the terms actually displayed."""
    service_id = selected.pop("_id")
    has_duration = selected.pop("_has_duration")
    claim = data.offers.get(field["key"])
    if not claim:
        # Old themes send no offers object at all. Accept those leads without
        # claiming that they saw the duration in the live catalogue.
        if has_duration and "offers" in data.model_fields_set:
            raise issue(409, "offer_changed")
        return field

    def verified(token: str) -> dict:
        saved = form_offers.read(token, form, data.locale)
        if not saved or saved["content_id"] != service_id or saved["slug"] != selected["value"]:
            raise issue(409, "offer_changed")
        return saved

    shown = verified(claim.current)
    if claim.previous:
        shown["previous"] = verified(claim.previous)
    selected["label"] = {data.locale: shown["title"]}
    return {**field, "offer": shown}


async def validate(
    form: Form,
    fields: list[dict],
    submission: Submission,
    files: dict[str, LeadFile],
) -> tuple[dict[str, str], list[dict]]:
    """Evaluate in definition order. An invisible parent hides all its descendants."""
    values = {}
    visible = []
    remaining = set(submission.values)
    attachments = set(files)
    offers = set(submission.offers)
    for field in fields:
        key, kind = field["key"], field["type"]
        rule = field["condition"]
        if rule and values.get(rule["field"]) != rule["value"]:
            continue
        if kind == "file":
            attachments.discard(key)
            if field["required"] and key not in files:
                raise issue(422, "invalid_field", field=key)
            if key in files and not await run_in_threadpool(valid_attachment, files[key]):
                raise issue(422, "invalid_field", field=key)
        else:
            remaining.discard(key)
            value = submission.values.get(key, "").strip()
            if kind == "checkbox" and key not in submission.values:
                value = "false"
            if not valid_value(field, value):
                raise issue(422, "invalid_field", field=key)
            if value:
                values[key] = value
            if kind in TYPES:
                # Retain the chosen localized title, not the entire catalog.
                field = {
                    **field,
                    "options": [dict(opt) for opt in field["options"] if opt["value"] == value],
                }
                if kind == "service" and value:
                    offers.discard(key)
                    field = _service_field(form, submission, field, field["options"][0])
        visible.append(field)
    if remaining or attachments or offers:
        raise issue(422, "invalid_submission")
    return values, visible
