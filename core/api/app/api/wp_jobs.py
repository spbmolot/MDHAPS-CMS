"""Operator-controlled checkpoints for verified WordPress imports."""

from datetime import timedelta
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.api.transfer_domain import (
    PRIVATE,
    Editor,
    Identifier,
    Session,
    domain_admin,
    media_writer,
    private_response,
)
from app.config import get_settings
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.db.models.audit import AuditLog
from app.db.models.wp_jobs import WordPressJob, WordPressRecord
from app.security.auth import require_human_user
from app.services import domain_proof, transfer_stage, wp_apply, wp_jobs, wp_reports, wp_source
from app.services.audit import record_audit, request_ip
from app.services.content_types import ensure_content_types_initialized

router = APIRouter(
    prefix="/transfer/wordpress/jobs",
    dependencies=[Depends(require_human_user), Depends(private_response)],
)
Action = Literal["pause", "resume", "apply", "recheck", "cancel"]
Kind = Literal["all", "post", "page", "link", "image"]


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: StrictBool = False
    stage_id: Identifier | None = None


class CommandRequest(JobRequest):
    expected_generation: int | None = Field(default=None, ge=0, strict=True)
    expected_phase: Literal["inventory", "recheck", "apply"] | None = None


class StartRequest(JobRequest):
    stage_id: Identifier
    wp_type: Literal["posts", "pages", "both"] = "both"
    media: StrictBool = False
    batch_size: int = Field(default=50, ge=1, le=50, strict=True)


def enqueue(background: BackgroundTasks, job_id: str, generation: int) -> None:
    background.add_task(wp_jobs.run, job_id, generation)


def interrupted(job: WordPressJob) -> bool:
    last = normalize_datetime_to_utc(job.updated_at)
    return bool(
        job.status == "running"
        and last
        and last + timedelta(seconds=transfer_stage.MAX_SCAN_SECONDS + 45) < utc_now()
    )


async def owned(
    session: Session, user: Editor, identifier: Identifier, *, lock: bool = False
) -> WordPressJob:
    domain_admin(user)
    query = select(WordPressJob).where(
        WordPressJob.id == identifier, WordPressJob.owner == user.user_id
    )
    job = await session.scalar(query.with_for_update() if lock else query)
    if not job:
        raise HTTPException(404, "job_missing")
    return job


async def describe(session: AsyncSession, job: WordPressJob) -> dict[str, Any]:
    counts = await session.execute(
        select(WordPressRecord.state, func.count())
        .where(WordPressRecord.job_id == job.id)
        .group_by(WordPressRecord.state)
    )
    info = {
        name: getattr(job, name)
        for name in (
            "id",
            "site",
            "wp_type",
            "media",
            "batch_size",
            "phase",
            "status",
            "error",
            "generation",
            "processed",
            "total",
            "batches",
            "requests",
        )
    }
    info.update(
        counts=dict(counts.tuples().all()),
        created_at=normalize_datetime_to_utc(job.created_at),
        updated_at=normalize_datetime_to_utc(job.updated_at),
    )
    if interrupted(job):
        info.update(status="paused", error="interrupted")
    info["proof_valid"] = False
    if job.status != "cancelled" and job.error not in (
        "proof_expired",
        "proof_failed",
        "transfer_limit",
    ):
        try:
            await wp_source.authority(job.owner, job.stage_id, job.site)
            info["proof_valid"] = True
        except HTTPException:
            pass
    return info


async def renewal_hints(session: AsyncSession, jobs: list[WordPressJob], items: list[dict]) -> None:
    """Remember only the public method. An audit entry never grants access."""
    waiting = {
        (job.owner, job.stage_id): info
        for job, info in zip(jobs, items, strict=True)
        if not info["proof_valid"] and info["status"] not in {"cancelled", "running"}
    }
    if not waiting:
        return
    rows = await session.execute(
        select(AuditLog.user_id, AuditLog.entity_id, AuditLog.payload["method"].as_string())
        .where(
            AuditLog.entity_type == "transfer",
            AuditLog.action == "transfer.verified",
            AuditLog.entity_id.in_([stage for _, stage in waiting]),
        )
    )
    for owner, stage_id, method in rows:
        if (owner, stage_id) in waiting and method in domain_proof.methods:
            waiting[owner, stage_id]["proof_method"] = method


async def save(
    session: Session,
    user: Editor,
    job: WordPressJob,
    action: str,
    request: Request,
    background: BackgroundTasks,
) -> dict[str, Any]:
    record_audit(
        session,
        user,
        f"transfer.wordpress.{action}",
        "transfer",
        job.id,
        {"phase": job.phase, "batch_size": job.batch_size, "media": job.media, "rights": True},
        ip=request_ip(request),
    )
    try:
        await session.commit()
    except (IntegrityError, StaleDataError) as exc:
        await session.rollback()
        raise HTTPException(409, "job_busy") from exc
    if job.status == "running":
        enqueue(background, job.id, job.generation)
    return await describe(session, job)


@router.get("")
async def jobs(user: Editor, session: Session) -> dict[str, Any]:
    domain_admin(user)
    items = await session.scalars(
        select(WordPressJob)
        .where(WordPressJob.owner == user.user_id)
        .order_by(WordPressJob.created_at.desc())
        .limit(30)
    )
    jobs = list(items)
    details = [await describe(session, job) for job in jobs]
    await renewal_hints(session, jobs, details)
    return {"jobs": details}


@router.post("", status_code=202)
async def start(
    body: StartRequest,
    user: Editor,
    session: Session,
    request: Request,
    background: BackgroundTasks,
) -> dict[str, Any]:
    domain_admin(user)
    if body.media:
        media_writer(user)
    if not body.confirm:
        raise HTTPException(422, "confirmation_required")
    # A lost HTTP response must not queue a second worker or create another copy.
    existing = await session.scalar(
        select(WordPressJob).where(
            WordPressJob.owner == user.user_id,
            (WordPressJob.id == body.stage_id) | (WordPressJob.stage_id == body.stage_id),
        )
    )
    if existing:
        if existing.id != body.stage_id or (
            existing.wp_type,
            existing.media,
            existing.batch_size,
        ) != (body.wp_type, body.media, body.batch_size):
            raise HTTPException(409, "job_busy")
        return await describe(session, existing)
    state = await wp_source.authority(user.user_id, body.stage_id)
    await ensure_content_types_initialized(session, get_settings())
    job = WordPressJob(
        id=body.stage_id,
        owner=user.user_id,
        active_owner=user.user_id,
        site=state["site"],
        stage_id=body.stage_id,
        media=body.media,
        batch_size=body.batch_size,
        wp_type=body.wp_type,
    )
    session.add(job)
    return await save(session, user, job, "start", request, background)


@router.get("/{identifier}")
async def progress(identifier: Identifier, user: Editor, session: Session) -> dict[str, Any]:
    job = await owned(session, user, identifier)
    info = await describe(session, job)
    await renewal_hints(session, [job], [info])
    return info


async def classify(session: AsyncSession, job: WordPressJob) -> None:
    # Keep all content. Only classify drafts that this particular job created.
    for kind in ("post", "page"):
        last = 0
        while True:
            rows = (
                await session.scalars(
                    select(WordPressRecord)
                    .where(
                        WordPressRecord.job_id == job.id,
                        WordPressRecord.kind == kind,
                        WordPressRecord.content_id != "",
                        WordPressRecord.wp_id > last,
                    )
                    .order_by(WordPressRecord.wp_id)
                    .limit(200)
                )
            ).all()
            if not rows:
                break
            bases = {(r.kind, r.wp_id): wp_jobs.baseline(r.baseline) for r in rows}
            states = await wp_apply.local_states(session, bases)
            for row in rows:
                row.state, row.reason = states[(row.kind, row.wp_id)], ""
            last = rows[-1].wp_id
            await session.flush()


@router.post("/{identifier}/{action}")
async def command(
    identifier: Identifier,
    action: Action,
    body: CommandRequest,
    user: Editor,
    session: Session,
    request: Request,
    background: BackgroundTasks,
) -> dict[str, Any]:
    job = await owned(session, user, identifier, lock=True)
    # A renewed read must never resume a draft import paused by another
    # tab. Check under the job lock before consuming the proof or queuing
    # work. Older clients without either expectation still resume manually.
    if body.expected_generation is not None or body.expected_phase is not None:
        if (
            action != "resume"
            or body.expected_generation != job.generation
            or body.expected_phase != job.phase
        ):
            raise HTTPException(409, "invalid_job")
        if job.phase == "apply" and not body.confirm:
            raise HTTPException(422, "confirmation_required")
    if action in ("apply", "cancel") and not body.confirm:
        raise HTTPException(422, "confirmation_required")
    if job.status == "cancelled":
        if action == "cancel":
            return await describe(session, job)
        raise HTTPException(409, "invalid_job")
    stale = interrupted(job)
    if action == "cancel":
        wp_jobs.halt(job, "")
        job.status = "cancelled"
        await classify(session, job)
    elif action == "pause":
        if job.status != "running":
            raise HTTPException(409, "invalid_job")
        wp_jobs.halt(job, "")
    else:
        if job.media:
            media_writer(user)
        if action == "resume":
            if (job.status != "paused" and not stale) or job.error == "source_changed":
                raise HTTPException(409, "invalid_job")
        elif action == "apply":
            if job.status != "ready":
                raise HTTPException(409, "invalid_job")
        elif job.status not in ("ready", "completed", "paused") and not stale:
            raise HTTPException(409, "invalid_job")
        stage_id = body.stage_id or job.stage_id
        if stage_id == job.stage_id and job.error in {
            "proof_failed",
            "proof_expired",
            "transfer_limit",
        }:
            raise HTTPException(410, "proof_expired")
        await wp_source.authority(user.user_id, stage_id, job.site)
        if action != "resume":
            job.phase = action
            job.processed = 0
            job.cursor = {"totals": job.cursor["totals"]} if action == "apply" else {}
            if action == "recheck":
                job.total = 0
                job.scan += 1
        job.generation += 1
        job.stage_id = stage_id
        job.status, job.error, job.active_owner = "running", "", job.owner
    return await save(session, user, job, action, request, background)


@router.get("/{identifier}/report")
async def report(
    identifier: Identifier,
    user: Editor,
    session: Session,
    kind: Kind = "all",
    state: str = Query("", max_length=48),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, Any]:
    job = await owned(session, user, identifier)
    return await wp_reports.report(session, job, kind, state, offset, limit)


@router.get("/{identifier}/report.csv")
async def export_report(identifier: Identifier, user: Editor, session: Session) -> Response:
    job = await owned(session, user, identifier)
    return wp_reports.download(job, redirects=False, headers=PRIVATE)


@router.get("/{identifier}/redirects.csv")
async def export_redirects(identifier: Identifier, user: Editor, session: Session) -> Response:
    job = await owned(session, user, identifier)
    return wp_reports.download(job, redirects=True, headers=PRIVATE)


@router.get("/{identifier}/summary.json")
async def summary(identifier: Identifier, user: Editor, session: Session) -> Response:
    job = await owned(session, user, identifier)
    return await wp_reports.summary(session, job, await describe(session, job), PRIVATE)
