"""User-bound, non-public staging for file and verified domain transfers."""

import secrets
import time
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db.session import get_session, get_session_context
from app.security.auth import TokenData, require_human_user, require_permission
from app.services import domain_migration as migration
from app.services import domain_proof as proof
from app.services import transfer_images as images
from app.services import transfer_stage as stage
from app.services.audit import record_audit, request_ip

Session = Annotated[AsyncSession, Depends(get_session)]
Editor = Annotated[TokenData, Depends(require_permission("content:write"))]
Identifier = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
PRIVATE = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; sandbox",
}


def private_response(response: Response) -> None:
    response.headers.update(PRIVATE)


router = APIRouter(
    prefix="/transfer", dependencies=[Depends(require_human_user), Depends(private_response)]
)


class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rights: StrictBool = False


class Challenge(Consent):
    site: str = Field(min_length=1, max_length=2048)
    method: Literal["dns", "file", "meta", "wordpress", "api"]


class Scan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["wordpress", "feed"]
    wp_type: Literal["both", "posts", "pages"] | None = None
    feed_path: str | None = Field(default=None, max_length=2048)
    media: StrictBool = False
    limit: int = Field(default=100, ge=1, le=1000, strict=True)


def domain_admin(user: TokenData) -> None:
    if not user.can("settings:manage"):
        raise HTTPException(403, "forbidden")


def media_writer(user: TokenData) -> None:
    if not user.can("media:write:own"):
        raise HTTPException(403, "forbidden")


def audit(
    session: AsyncSession, user: TokenData, event: str, state: stage.State, ip: str | None
) -> None:
    details: dict[str, Any] = {
        "rights": True,
        "requests": state["requests"],
        "images": len(state["images"]),
    }
    if "site" in state:
        details.update(
            host=urlsplit(state["site"]).netloc, method=state["method"], attempts=state["attempts"]
        )
    if state.get("error"):
        details["error"] = state["error"]
    record_audit(session, user, "transfer." + event, "transfer", state["id"], details, ip=ip)


@router.get("/wordpress-plugin")
async def wordpress_plugin(user: Editor) -> Response:
    domain_admin(user)
    plugin = Path(__file__).with_name("mdhaps-ownership.php")
    return Response(
        plugin.read_bytes(),
        media_type="application/octet-stream",
        headers={**PRIVATE, "Content-Disposition": 'attachment; filename="mdhaps-ownership.php"'},
    )


@router.post("/stage")
async def file_stage(
    body: Consent, user: Editor, session: Session, request: Request
) -> dict[str, Any]:
    media_writer(user)
    if not body.rights:
        raise HTTPException(422, "rights_required")
    state = await stage.start(user.user_id, state="ready")
    audit(session, user, "stage", state, request_ip(request))
    return {"id": state["id"], "expires_in": stage.seconds(state)}


@router.post("/stage/{identifier}/media")
async def add_picture(identifier: Identifier, user: Editor, request: Request) -> dict[str, str]:
    media_writer(user)
    state = await stage.read(user.user_id, identifier)
    if "site" in state or state["state"] != "ready":
        raise HTTPException(409, "invalid_stage")
    mime = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if mime not in images.TYPES.values():
        raise HTTPException(422, "invalid_media")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > images.MAX_BYTES:
            raise HTTPException(413, "too_large")
        data.extend(chunk)
    await stage.quota("picture:" + user.user_id, 200, 900)
    image = await run_in_threadpool(images.clean, bytes(data), mime)
    fields: dict[str, str] = {}
    url = images.add(state, image, fields)
    await stage.update(user.user_id, state, fields=fields)
    return {"url": url}


@router.get("/stage/{identifier}/media/{digest}")
async def get_picture(
    identifier: Identifier, digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")], user: Editor
) -> Response:
    media_writer(user)
    state = await stage.read(user.user_id, identifier)
    stage.require_owner_permissions(user, state)
    if digest not in state["images"]:
        raise HTTPException(404, "stage_missing")
    return Response(
        await images.load(user.user_id, identifier, digest),
        media_type=state["images"][digest]["mime"],
        headers=PRIVATE,
    )


@router.delete("/stage/{identifier}", status_code=204, response_class=Response)
async def remove_stage(
    identifier: Identifier, user: Editor, session: Session, request: Request
) -> Response:
    state = await stage.cancel(user.user_id, identifier)
    if state:
        audit(session, user, "cancel", state, request_ip(request))
    return Response(status_code=204, headers=PRIVATE)


@router.get("/stage/{identifier}")
async def progress(identifier: Identifier, user: Editor) -> dict[str, Any]:
    state = await stage.read(user.user_id, identifier)
    stage.require_owner_permissions(user, state)
    if (
        state["state"] == "scanning"
        and time.time() > state["started"] + stage.MAX_SCAN_SECONDS + 15
    ):
        state = await stage.update(
            user.user_id, state, state="failed", error="source_unavailable", token=None
        )
    return {
        **{k: state[k] for k in ("state", "requests", "error", "wp_counts") if k in state},
        "expires_in": stage.seconds(state),
    }


@router.post("/domain/challenge")
async def challenge(
    body: Challenge, user: Editor, session: Session, request: Request
) -> dict[str, Any]:
    domain_admin(user)
    if not body.rights:
        raise HTTPException(422, "rights_required")
    try:
        site = proof.site_url(body.site if "://" in body.site else "https://" + body.site)
        token = secrets.token_urlsafe(32)
        instructions = proof.instructions(site, body.method, token)
    except (ValueError, proof.ExportError) as exc:
        raise HTTPException(422, "invalid_site") from exc
    state = await stage.start(
        user.user_id, state="challenge", site=site, method=body.method, token=token
    )
    audit(session, user, "challenge", state, request_ip(request))
    return dict(
        id=state["id"],
        site=site,
        method=body.method,
        expires_in=stage.seconds(state),
        **instructions,
    )


async def domain_state(user: TokenData, identifier: str, required: str) -> stage.State:
    domain_admin(user)
    try:
        state = await stage.read(user.user_id, identifier)
    except HTTPException as exc:
        if exc.status_code == 404:
            raise HTTPException(404, "proof_expired") from exc
        raise
    if state["state"] != required or "site" not in state:
        raise HTTPException(409, "invalid_stage")
    if int(state.get("proof_until", state["expires"])) <= time.time():
        raise HTTPException(410, "proof_expired")
    return state


def error_code(exc: Exception) -> str:
    if isinstance(exc, HTTPException) and exc.detail in (
        "too_many",
        "too_large",
        "transfer_limit",
        "transfer_busy",
        "invalid_export",
        "invalid_media",
    ):
        return str(exc.detail)
    if isinstance(exc, proof.ProofError):
        return "proof_failed"
    return "source_unavailable"


@router.post("/domain/{identifier}/verify")
async def verify(
    identifier: Identifier, user: Editor, session: Session, request: Request
) -> dict[str, Any]:
    state = await domain_state(user, identifier, "challenge")
    if state["attempts"] >= stage.MAX_ATTEMPTS:
        raise HTTPException(429, "transfer_limit")
    state = await stage.update(
        user.user_id, state, state="verifying", attempts=state["attempts"] + 1
    )
    budget = migration.budget_for(user.user_id, state)
    await session.commit()
    try:
        detected, feed = await run_in_threadpool(migration.identify, budget)
    except (proof.ExportError, ValueError, OSError, HTTPException) as exc:
        code = error_code(exc)
        state = await stage.update(user.user_id, budget.state, state="challenge", error=code)
        audit(session, user, "verify_failed", state, request_ip(request))
        await session.commit()
        raise HTTPException(
            exc.status_code if isinstance(exc, HTTPException) else 422, code
        ) from exc
    state = await stage.update(
        user.user_id,
        budget.state,
        state="verified",
        error=None,
        proof_until=state["expires"],
        expires=int(time.time()) + stage.STAGE_TTL,
    )
    audit(session, user, "verified", state, request_ip(request))
    return {"detected": detected, "feed_path": feed, "expires_in": stage.seconds(state)}


async def _download(user: TokenData, state: stage.State, ip: str | None) -> None:
    budget = migration.budget_for(user.user_id, state)
    try:
        try:
            metadata, fields = await run_in_threadpool(migration.download, budget)
            if time.monotonic() > budget.deadline:
                raise HTTPException(429, "transfer_limit")
            state = await stage.update(
                user.user_id,
                budget.state,
                state="failed" if metadata.get("error") else "ready",
                token=None,
                fields=fields,
                **metadata,
            )
        except Exception as exc:
            # Never expose exceptions containing a source URL, response body or proof.
            state = await stage.update(
                user.user_id, budget.state, state="failed", token=None, error=error_code(exc)
            )
    except HTTPException:
        # The owner cancelled/replaced the workspace or storage became unavailable.
        # Never write a stale snapshot back to Redis.
        return
    async with get_session_context() as session:
        audit(session, user, "scan_" + state["state"], state, ip)
        await session.commit()


@router.post("/domain/{identifier}/scan", status_code=202)
async def scan(
    identifier: Identifier,
    body: Scan,
    user: Editor,
    session: Session,
    request: Request,
    background: BackgroundTasks,
) -> dict[str, Any]:
    state = await domain_state(user, identifier, "verified")
    if body.media:
        media_writer(user)
    if body.kind == "feed":
        if body.wp_type is not None:
            raise HTTPException(422, "invalid_export")
        if body.media:
            raise HTTPException(422, "invalid_media")
        body.feed_path = migration.feed_location(state["site"], body.feed_path)
    elif body.feed_path is not None:
        raise HTTPException(422, "invalid_site")
    state = await stage.update(
        user.user_id, state, state="scanning", started=int(time.time()), **body.model_dump()
    )
    ip = request_ip(request)
    audit(session, user, "scan", state, ip)
    await session.commit()
    background.add_task(_download, user, state, ip)
    return {"state": "scanning", "expires_in": stage.seconds(state)}
