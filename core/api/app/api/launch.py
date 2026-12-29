"""Review launch evidence without touching website content or publishing."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.core_models import Role
from app.db.session import get_session
from app.security.auth import TokenData, require_human_user
from app.services.audit import record_audit, request_ip
from app.services.launch import ACTION, apply_decision, ready, report

router = APIRouter()
Session = Annotated[AsyncSession, Depends(get_session)]
Config = Annotated[Settings, Depends(get_settings)]


def operator(user: TokenData = Depends(require_human_user)) -> TokenData:
    if user.role not in {"admin", "super_admin"} or not user.can("settings:manage"):
        raise HTTPException(403, "Administrator access required")
    return user


Actor = Annotated[TokenData, Depends(operator)]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[a-z]{1,32}$")
    snapshot: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["accepted", "verified", "revoked"]
    # Keep only a ticket reference, never names, client data or passwords.
    reference: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")


def public_report(data: dict) -> dict:
    for item in data["items"]:
        item.pop("_basis", None)
    return data


@router.get("")
async def inspect_site(user: Actor, session: Session, cfg: Config, response: Response) -> dict:
    response.headers["Cache-Control"] = "private, no-store"
    data = await report(session, cfg, owner=user.role == "super_admin")
    return public_report(data)


@router.post(
    "/decisions", status_code=204, responses={200: {"description": "Updated launch report"}}
)
async def decide(
    body: Decision,
    request: Request,
    user: Actor,
    session: Session,
    cfg: Config,
    include_report: bool = False,
) -> Response:
    if user.role != "super_admin":
        raise HTTPException(403, "Only the site operator may attest owner approval")
    # Serialize decisions for this installation. GET requests never take a write lock.
    await session.scalar(select(Role.id).where(Role.name == "super_admin").with_for_update())
    latest = await report(session, cfg, owner=True)
    item = next((x for x in latest["items"] if x["code"] == body.code), None)
    allowed = {
        "warning": "accepted",
        "manual": "verified",
        "verified": "revoked",
        "accepted": "revoked",
    }
    if not item or item["snapshot"] != body.snapshot or allowed.get(item["state"]) != body.decision:
        raise HTTPException(409, "Check is no longer eligible. Refresh the report.")
    decision = record_audit(
        session,
        user,
        ACTION,
        "launch",
        body.code,
        {"decision": body.decision, "reference": body.reference, "snapshot": item["_basis"]},
        request_ip(request),
    )
    if include_report:
        # Keep existing 204 clients compatible. The UI reuses the checks just
        # performed under the decision lock, updating only the affected item.
        await session.flush()
        apply_decision(item, decision)
        latest["ready"] = ready(latest["items"])
        return JSONResponse(
            jsonable_encoder(public_report(latest)), headers={"Cache-Control": "private, no-store"}
        )
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
