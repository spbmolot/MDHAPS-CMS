"""Agency console. No direct login or delegated credentials for managed sites."""

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.admin import UserCreate, create_user
from app.config import Settings, get_settings
from app.db.core_models import Role, User
from app.db.session import get_session
from app.schemas.fleet import (
    Backup,
    Brand,
    Client,
    ClientCreate,
    Dashboard,
    Members,
    NewSite,
    Revision,
    Rollout,
    RolloutRequest,
    Run,
    Site,
    SiteId,
)
from app.security.auth import TokenData, require_human_user
from app.security.permissions import FLEET_CLIENT
from app.services import fleet, fleet_rollouts
from app.services.audit import record_audit, request_ip

router = APIRouter()


def manager(user: TokenData = Depends(require_human_user)) -> TokenData:
    if not fleet.manager(user.role, user.permissions):
        raise fleet.issue(403, "fleet_admin_required")
    return user


def storage(settings: Settings = Depends(get_settings)) -> Path:
    if not settings.fleet_dir:
        raise fleet.issue(404, "fleet_disabled")
    return settings.fleet_dir


def _clients() -> Select[tuple[str, str, str]]:
    return (
        select(User.id, User.email, User.username)
        .join(Role, User.role_id == Role.id)
        .where(Role.name == FLEET_CLIENT, User.is_active.is_(True))
        .order_by(User.username)
    )


async def _check_members(session: AsyncSession, data: Members) -> None:
    if data.client_ids:
        ids = await session.scalars(_clients().where(User.id.in_(data.client_ids)))
        if set(ids) != set(data.client_ids):
            raise fleet.issue(422, "invalid_client")


@router.get("/brand")
def public_brand(settings: Settings = Depends(get_settings)) -> Brand | None:
    """Only the visual identity is available on the login screen."""
    return fleet.branding(settings.fleet_dir) if settings.fleet_dir else None


@router.put("/brand")
async def save_brand(
    data: Brand,
    request: Request,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
    session: AsyncSession = Depends(get_session),
) -> Brand:
    result = await run_in_threadpool(fleet.branding, root, data)
    record_audit(
        session,
        user,
        "fleet.brand",
        "fleet",
        None,
        payload=data.model_dump(),
        ip=request_ip(request),
    )
    return result


@router.get("")
async def dashboard(
    user: TokenData = Depends(require_human_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Dashboard:
    root = settings.fleet_dir
    if not root:
        return Dashboard()
    manage = fleet.manager(user.role, user.permissions)
    if not manage and user.role != FLEET_CLIENT:
        raise fleet.issue(403, "fleet_access_required")
    clients = (
        [
            Client.model_validate(row, from_attributes=True)
            for row in await session.execute(_clients())
        ]
        if manage
        else []
    )
    return Dashboard(
        enabled=True,
        manage=manage,
        brand=await run_in_threadpool(fleet.branding, root),
        clients=clients,
        templates=["default", "studio"] if manage else [],
        sites=await run_in_threadpool(fleet.projects, root, None if manage else user.user_id),
    )


@router.post("/clients", status_code=201, dependencies=[Depends(storage)])
async def create_client(
    data: ClientCreate,
    request: Request,
    background: BackgroundTasks,
    user: TokenData = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> Client:
    password = data.password.get_secret_value()
    if len(password) < 8 or len(password.encode("utf-8")) > 72:
        raise fleet.issue(422, "invalid_password_length")
    # Use the normal user creation path for hashing, auditing and webhooks.
    role = await session.scalar(select(Role).where(Role.name == FLEET_CLIENT))
    try:
        if not role:
            role = Role(name=FLEET_CLIENT, permissions=[], description="Assigned projects only")
            session.add(role)
            await session.flush()
        account = await create_user(
            UserCreate(
                username=data.username, email=data.email, password=password, role_id=role.id
            ),
            request,
            background,
            user,
            session,
        )
    except IntegrityError as exc:
        raise fleet.issue(409, "client_conflict") from exc
    return Client.model_validate(account)


@router.post("/sites", status_code=201)
async def create_site(
    data: NewSite,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
    session: AsyncSession = Depends(get_session),
) -> Site:
    await _check_members(session, data)
    # Release the console's DB connection before any long-running local work.
    await session.commit()
    return await run_in_threadpool(
        fleet.run, root, data.id, user.user_id, Run(action="provision"), data
    )


@router.put("/sites/{site_id}/access")
async def change_access(
    site_id: SiteId,
    data: Members,
    request: Request,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
    session: AsyncSession = Depends(get_session),
) -> Site:
    if "client_ids" not in data.model_fields_set:
        raise fleet.issue(422, "client_ids_required")
    await _check_members(session, data)
    result = await run_in_threadpool(fleet.set_access, root, site_id, data.client_ids, user.user_id)
    record_audit(
        session,
        user,
        "fleet.access",
        "fleet",
        site_id,
        payload=data.model_dump(),
        ip=request_ip(request),
    )
    return result


@router.get("/sites/{site_id}/backups")
def backups(
    site_id: SiteId,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
) -> list[Backup]:
    return fleet.backups(root, site_id)


@router.post("/sites/{site_id}/actions")
async def action(
    site_id: SiteId,
    data: Run,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
    session: AsyncSession = Depends(get_session),
) -> Site:
    await session.commit()
    return await run_in_threadpool(fleet.run, root, site_id, user.user_id, data)


@router.post("/sites/{site_id}/reconcile")
def acknowledge_submissions(
    site_id: SiteId,
    data: Revision,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
) -> Site:
    return fleet.reconcile(root, site_id, user.user_id, data.revision)


@router.get("/rollouts")
def rollouts(
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
) -> list[Rollout]:
    return fleet_rollouts.recent(root)


@router.post("/rollouts", status_code=202)
def begin_rollout(
    data: RolloutRequest,
    background: BackgroundTasks,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
) -> Rollout:
    plan = fleet_rollouts.create(root, data.site_ids, user.user_id)
    background.add_task(fleet_rollouts.run, root, plan.id, plan.revision)
    return plan


@router.post("/rollouts/{rollout_id}/advance", status_code=202)
def continue_rollout(
    rollout_id: str,
    data: Revision,
    background: BackgroundTasks,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
) -> Rollout:
    plan = fleet_rollouts.decide(root, rollout_id, user.user_id, data.revision, False)
    background.add_task(fleet_rollouts.run, root, plan.id, plan.revision)
    return plan


@router.post("/rollouts/{rollout_id}/cancel")
def stop_rollout(
    rollout_id: str,
    data: Revision,
    user: TokenData = Depends(manager),
    root: Path = Depends(storage),
) -> Rollout:
    return fleet_rollouts.decide(root, rollout_id, user.user_id, data.revision, True)
