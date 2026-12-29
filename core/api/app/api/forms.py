"""Site-local form builder, anonymous submissions and private lead inbox."""

from collections import defaultdict
from typing import Annotated, Any, Literal, cast
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import ValidationError
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.core import analytics
from app.core.datetimes import utc_now
from app.db.core_models import Content
from app.db.form_models import Form, Lead, LeadFile
from app.db.session import get_session
from app.schemas.forms import (
    MAX_OFFER_TOKEN,
    Attachment,
    CatalogPage,
    Channel,
    Delivery,
    EditForm,
    EditLead,
    FieldFocus,
    FormInput,
    FormOut,
    Forms,
    Language,
    LeadOut,
    Leads,
    LeadStatus,
    PublicForm,
    ReconcileDelivery,
    View,
)
from app.security.auth import TokenData, require_permission
from app.services import form_catalog
from app.services import form_delivery as delivery
from app.services import form_submissions as submissions
from app.services.audit import record_audit, request_ip
from app.services.form_submissions import issue

router = APIRouter()
Session = Annotated[AsyncSession, Depends(get_session)]
Builder = Annotated[TokenData, Depends(require_permission("forms:manage"))]
Operator = Annotated[TokenData, Depends(require_permission("leads:manage"))]
Reader = Annotated[TokenData, Depends(require_permission("forms:manage", "leads:manage"))]


async def _forms(session: AsyncSession, forms: list[Form]) -> list[FormOut]:
    if not forms:
        return []
    counts: defaultdict[str, dict[LeadStatus, int]] = defaultdict(dict)
    for form_id, status, total in await session.execute(
        select(Lead.form_id, Lead.status, func.count())
        .where(Lead.form_id.in_([form.id for form in forms]))
        .group_by(Lead.form_id, Lead.status)
    ):
        counts[form_id][status] = total
    return [
        FormOut(
            **PublicForm.model_validate(form).model_dump(),
            id=form.id,
            published=form.published,
            channels=form.channels,
            views=form.views,
            submissions=sum(n for s, n in counts[form.id].items() if s != "spam"),
            counts=counts[form.id],
            created_at=form.created_at,
            updated_at=form.updated_at,
        )
        for form in forms
    ]


def _check_channels(data: FormInput, previous: Form | None = None) -> None:
    # A credentials outage must not prevent an owner from unpublishing a form.
    retained = previous.channels if previous and (previous.published or not data.published) else []
    if set(data.channels).difference(retained, delivery.configured_channels()):
        raise issue(422, "channel_unavailable")


async def _check_catalog(session: AsyncSession, data: FormInput) -> None:
    """Check prerequisites only when publishing. Content changes never rewrite a form."""
    if not data.published:
        return
    required = [item for item in data.fields if item.required and item.type in form_catalog.TYPES]
    if not required:
        return
    types = await session.scalars(
        select(Content.content_type_id)
        .where(
            Content.status == "published", Content.content_type_id.in_({f.type for f in required})
        )
        .distinct()
    )
    available = set(types)
    for item in required:
        if item.type not in available:
            raise issue(422, "catalog_empty", field=item.key, kind=item.type)


@router.get("/forms/catalog-impact")
async def catalog_impact(
    content_id: str,
    session: Session,
    user: Annotated[TokenData, Depends(require_permission("content:publish", "content:delete"))],
) -> dict[str, int]:
    """Preflight only. Never expose the form definition to a content editor."""
    kind = await session.scalar(
        select(Content.content_type_id).where(
            Content.id == content_id,
            Content.status == "published",
            Content.content_type_id.in_(form_catalog.TYPES),
        )
    )
    if not kind or await session.scalar(
        select(Content.id)
        .where(
            Content.status == "published", Content.content_type_id == kind, Content.id != content_id
        )
        .limit(1)
    ):
        return {"affected": 0}
    forms = await session.scalars(select(Form.fields).where(Form.published.is_(True)))
    return {
        "affected": sum(
            any(field["type"] == kind and field["required"] for field in fields) for fields in forms
        )
    }


@router.get("/forms/options")
async def catalog_options(
    session: Session, user: Builder, locale: Language = "ru"
) -> dict[str, list[dict[str, Any]]]:
    return {
        kind: (await form_catalog.page(session, locale, kind)).options
        for kind in ("service", "specialist")
    }


@router.get("/forms")
async def list_forms(session: Session, user: Reader) -> Forms:
    rows = await session.scalars(select(Form).order_by(Form.created_at.desc(), Form.id))
    forms = await _forms(session, list(rows))
    needed = {
        field["type"]
        for form in forms
        if form.published
        for field in form.fields
        if field["required"] and field["type"] in form_catalog.TYPES
    }
    missing = {
        kind
        for kind in needed
        if not await session.scalar(
            select(Content.id)
            .where(Content.content_type_id == kind, Content.status == "published")
            .limit(1)
        )
    }
    return Forms(
        forms=forms,
        blocked_forms=[
            form.id
            for form in forms
            if form.published
            and any(field["type"] in missing and field["required"] for field in form.fields)
        ],
        available_channels=cast(list[Channel], delivery.configured_channels()),
    )


@router.post("/forms", status_code=201)
async def create_form(
    data: FormInput, request: Request, session: Session, user: Builder
) -> FormOut:
    _check_channels(data)
    await _check_catalog(session, data)
    form = Form(**data.model_dump(), created_at=utc_now())
    session.add(form)
    try:
        await session.flush()
    except IntegrityError:
        raise issue(409, "slug_taken") from None
    record_audit(session, user, "form.create", "form", form.id, ip=request_ip(request))
    return (await _forms(session, [form]))[0]


@router.put("/forms/{form_id}")
async def edit_form(
    form_id: str, data: EditForm, request: Request, session: Session, user: Builder
) -> FormOut:
    current = await session.get(Form, form_id)
    if not current:
        raise issue(404, "form_not_found")
    if current.slug != data.slug:
        raise issue(422, "slug_immutable")
    if current.version != data.version:
        raise issue(409, "version_conflict")
    _check_channels(data, current)
    await _check_catalog(session, data)
    form = await session.scalar(
        update(Form)
        .where(Form.id == form_id, Form.version == data.version)
        .values(**data.model_dump(exclude={"version", "slug"}), version=data.version + 1)
        .returning(Form)
        .execution_options(populate_existing=True)
    )
    if not form:
        raise issue(409, "version_conflict")
    record_audit(
        session,
        user,
        "form.update",
        "form",
        form_id,
        {"version": form.version, "published": form.published, "channels": form.channels},
        ip=request_ip(request),
    )
    return (await _forms(session, [form]))[0]


async def _published(session: AsyncSession, slug: str) -> Form:
    form = await session.scalar(select(Form).filter_by(slug=slug, published=True))
    if not form:
        raise issue(404, "form_not_found")
    return form


@router.get("/public/forms/{slug}")
async def public_form(
    slug: str,
    response: Response,
    session: Session,
    locale: Language = "ru",
    offer: Annotated[str | None, Query(max_length=MAX_OFFER_TOKEN)] = None,
    service: Annotated[str | None, Query(max_length=255)] = None,
    specialist: Annotated[str | None, Query(max_length=255)] = None,
    link_service: Annotated[str | None, Query(max_length=255)] = None,
) -> PublicForm:
    response.headers["Cache-Control"] = "no-store"
    form = await _published(session, slug)
    result = PublicForm.model_validate(form)
    if link_service is not None:
        # Studio only needs to know whether the link is available. On a service
        # detail page include just that service’s signed offer, not the catalogue.
        field = next((item for item in form.fields if item["type"] == "service"), None)
        result.fields = []
        if link_service and field:
            data = await form_catalog.page(
                session, locale, "service", form=form, selected=link_service, exact=True
            )
            result.fields = [{**field, "options": data.options}]
    else:
        result.fields = await form_catalog.fields_for(
            session, form, locale, previous=offer, service=service, specialist=specialist
        )
    return result


@router.get("/public/forms/{slug}/options")
async def public_options(
    slug: str,
    response: Response,
    session: Session,
    kind: Literal["service", "specialist"],
    version: Annotated[int, Query(ge=1, le=2_147_483_646)],
    locale: Language = "ru",
    q: Annotated[str, Query(max_length=100)] = "",
    cursor: Annotated[str | None, Query(max_length=4096)] = None,
    selected: Annotated[str | None, Query(max_length=255)] = None,
) -> CatalogPage:
    response.headers["Cache-Control"] = "no-store"
    form = await _published(session, slug)
    if form.version != version:
        raise issue(409, "version_conflict")
    if not any(f["type"] == kind for f in form.fields):
        raise issue(404, "field_not_found")
    return await form_catalog.page(
        session, locale, kind, form=form, q=q, cursor=cursor, selected=selected
    )


def _tracked(request: Request) -> bool:
    return (
        analytics.analytics_enabled()
        and "x-mdhaps-source" in request.headers
        and request.headers.get("dnt") != "1"
        and request.headers.get("sec-gpc") != "1"
        and not analytics.is_bot(request.headers.get("user-agent", ""))
    )


@router.post("/public/forms/{slug}/view")
async def view(
    slug: str, data: View, request: Request, response: Response, session: Session
) -> dict[str, str]:
    form = await _published(session, slug)
    response.headers["Cache-Control"] = "no-store"
    await submissions.throttle(session, request, form.id, submit=False)
    track = _tracked(request)
    token = await submissions.challenge(session, form.id, data, track=track)
    await session.commit()
    if track:
        analytics.record_form_event(
            token=token,
            slug=slug,
            version=data.version,
            locale=data.locale,
            event="open",
            source=request.headers["x-mdhaps-source"],
        )
    return {"token": token}


@router.post("/public/forms/{slug}/field", status_code=204, response_class=Response)
async def record_focus(slug: str, request: Request, session: Session) -> Response:
    """Best effort only. Do not reflect a token, reject a form, or reveal which tokens exist."""
    empty = Response(status_code=204)
    if not _tracked(request):
        return empty
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 512:
            return empty
        body.extend(chunk)
    try:
        data = FieldFocus.model_validate_json(body)
    except ValidationError:
        return empty
    if view := await submissions.focus(session, slug, data):
        analytics.record_form_event(
            token=data.token,
            slug=slug,
            version=view.version,
            locale=view.locale,
            event="field",
            field=data.field,
        )
    return empty


@router.post("/public/forms/{slug}/submit", status_code=201)
async def submit(slug: str, request: Request, session: Session) -> dict[str, bool]:
    form = await _published(session, slug)
    await submissions.throttle(session, request, form.id, submit=True)
    data, files = await submissions.multipart(request)
    if data.version != form.version:
        raise issue(409, "version_conflict")
    current = await submissions.consume(session, form.id, data)
    fields = await form_catalog.selected_fields(session, current, data)
    values, snapshot = await submissions.validate(current, fields, data, files)
    now = utc_now()
    lead = Lead(
        form_id=current.id,
        form_title=current.title,
        form_slug=current.slug,
        form_version=current.version,
        fields=snapshot,
        values=values,
        locale=data.locale,
        created_at=now,
        consent_at=now,
        history=[{"at": now.isoformat(), "actor_id": None, "status": "new", "note": ""}],
    )
    session.add(lead)
    await session.flush()
    for item in files.values():
        item.lead_id = lead.id
        session.add(item)
    delivery.enqueue(session, lead.id, current.channels)
    # Acknowledge the submission only after the files and jobs have committed.
    await session.commit()
    if data.token.startswith("a.") and _tracked(request):
        analytics.record_form_event(
            token=data.token,
            slug=slug,
            version=data.version,
            locale=data.locale,
            event="submit",
        )
    return {"ok": True}


async def _leads(session: AsyncSession, rows: list[Lead]) -> list[LeadOut]:
    if not rows:
        return []
    ids = [lead.id for lead in rows]
    files = defaultdict(list)
    for item in await session.scalars(
        select(LeadFile).where(LeadFile.lead_id.in_(ids)).order_by(LeadFile.key)
    ):
        files[item.lead_id].append(item)
    jobs = await delivery.deliveries(session, ids)
    return [
        LeadOut(
            id=lead.id,
            version=lead.version,
            form_id=lead.form_id,
            form_title=lead.form_title,
            form_slug=lead.form_slug,
            form_version=lead.form_version,
            locale=cast(Language, lead.locale),
            status=cast(LeadStatus, lead.status),
            note=lead.note,
            history=lead.history,
            created_at=lead.created_at,
            consent_at=lead.consent_at,
            values=lead.values,
            fields=lead.fields,
            files=[Attachment.model_validate(item) for item in files[lead.id]],
            deliveries=[Delivery.model_validate(job) for job in jobs.get(lead.id, [])],
        )
        for lead in rows
    ]


async def _lead(session: AsyncSession, lead_id: str, lock: bool = False) -> Lead:
    row = await session.get(Lead, lead_id, with_for_update=lock)
    if row is None:
        raise issue(404, "lead_not_found")
    return row


@router.get("/leads")
async def list_leads(
    session: Session,
    user: Operator,
    form_id: str | None = None,
    status: LeadStatus | None = None,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Leads:
    criteria = []
    if status:
        criteria.append(Lead.status == status)
    if form_id:
        criteria.append(Lead.form_id == form_id)
    total = await session.scalar(select(func.count()).select_from(Lead).where(*criteria))
    rows = await session.scalars(
        select(Lead)
        .where(*criteria)
        .order_by(Lead.created_at.desc(), Lead.id)
        .offset(offset)
        .limit(limit)
    )
    return Leads(total=total or 0, items=await _leads(session, list(rows)))


@router.get("/leads/{lead_id}")
async def lead_detail(lead_id: str, session: Session, user: Operator) -> LeadOut:
    return (await _leads(session, [await _lead(session, lead_id)]))[0]


@router.patch("/leads/{lead_id}")
async def update_lead(
    lead_id: str, data: EditLead, request: Request, session: Session, user: Operator
) -> LeadOut:
    current = await _lead(session, lead_id, lock=True)
    entry = {
        "at": utc_now().isoformat(),
        "actor_id": user.user_id,
        "status": data.status,
        "note": data.note,
    }
    lead = await session.scalar(
        update(Lead)
        .where(Lead.id == lead_id, Lead.version == data.version)
        .values(
            version=data.version + 1,
            status=data.status,
            note=data.note,
            history=[*current.history[-99:], entry],
        )
        .returning(Lead)
        .execution_options(populate_existing=True)
    )
    if not lead:
        raise issue(409, "version_conflict")
    if lead.status == "spam":
        await delivery.cancel(session, lead_id)
    record_audit(
        session,
        user,
        "lead.update",
        "lead",
        lead_id,
        {"status": lead.status, "version": lead.version},
        ip=request_ip(request),
    )
    return (await _leads(session, [lead]))[0]


@router.get("/leads/{lead_id}/files/{file_id}")
async def download(
    lead_id: str, file_id: str, request: Request, session: Session, user: Operator
) -> Response:
    item = await session.scalar(
        select(LeadFile).filter_by(lead_id=lead_id, id=file_id).options(undefer(LeadFile.data))
    )
    if not item:
        raise issue(404, "file_not_found")
    record_audit(
        session,
        user,
        "lead.download",
        "lead",
        lead_id,
        {"file_id": file_id},
        ip=request_ip(request),
    )
    return Response(
        item.data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(item.name, safe=""),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.post("/leads/{lead_id}/reconcile")
async def reconcile(
    lead_id: str, data: ReconcileDelivery, request: Request, session: Session, user: Operator
) -> dict[str, bool]:
    lead = await _lead(session, lead_id, lock=True)
    if lead.status == "spam":
        raise issue(409, "spam")
    if not await delivery.reconcile(session, lead_id, data.decision, data.attempts):
        raise issue(409, "delivery_conflict")
    record_audit(
        session,
        user,
        "lead.reconcile",
        "lead",
        lead_id,
        {"decision": data.decision, "attempts": data.attempts},
        ip=request_ip(request),
    )
    return {"ok": True}


@router.post("/leads/{lead_id}/retry")
async def retry(lead_id: str, request: Request, session: Session, user: Operator) -> dict[str, int]:
    lead = await _lead(session, lead_id, lock=True)
    if lead.status == "spam":
        raise issue(409, "spam")
    count = await delivery.retry(session, lead_id)
    record_audit(
        session, user, "lead.retry", "lead", lead_id, {"count": count}, ip=request_ip(request)
    )
    return {"queued": count}


@router.delete("/leads/{lead_id}", status_code=204)
async def erase(
    lead_id: str,
    request: Request,
    session: Session,
    user: Operator,
    version: int = Query(..., ge=1, le=2_147_483_647),
) -> Response:
    await _lead(session, lead_id, lock=True)
    # SQLite does not always enforce ON DELETE CASCADE. Delete children explicitly
    # in the same transaction and roll it back if a newer edit won the race.
    await delivery.remove(session, lead_id)
    await session.execute(delete(LeadFile).where(LeadFile.lead_id == lead_id))
    removed = await session.scalar(
        delete(Lead).where(Lead.id == lead_id, Lead.version == version).returning(Lead.id)
    )
    if not removed:
        raise issue(409, "version_conflict")
    record_audit(session, user, "lead.delete", "lead", lead_id, ip=request_ip(request))
    return Response(status_code=204)
