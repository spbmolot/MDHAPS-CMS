"""Virtual folders, collections, exact duplicate matching and batch preview refresh."""

import asyncio
import hashlib
import unicodedata
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import Connection, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.webhooks import WebhookEvent
from app.db.core_models import Media
from app.db.models.media_library import MediaCollectionItem, MediaFingerprint, MediaGroup
from app.db.session import get_session
from app.security.auth import TokenData, require_permission
from app.services.audit import record_audit, request_ip
from app.services.events import emit_media_event
from app.services.media_variants import CACHE_TAG, FORMATS, generate_variants
from app.services.sync_jobs import deliver_background, enqueue, theme_enabled

router = APIRouter(prefix="/library")
Session = Annotated[AsyncSession, Depends(get_session)]
Manager = Annotated[TokenData, Depends(require_permission("media:write"))]
Reader = Annotated[TokenData, Depends(require_permission("media:read"))]
Writer = Annotated[TokenData, Depends(require_permission("media:write:own"))]
MAX_FILE_SIZE = 10 * 1024 * 1024
BATCH_SIZE = 20


def ensure_can_modify(user: TokenData, media: Media) -> None:
    """Check every row in a batch, before changing any of them."""
    if not user.can("media:write") and (
        not user.can("media:write:own") or media.uploaded_by != user.user_id
    ):
        raise HTTPException(403, "You can modify only media you uploaded")


def _name(raw: str) -> str:
    value = unicodedata.normalize("NFC", raw).strip()
    if (
        not value
        or len(value) > 100
        or not value.isprintable()
        or value in {".", ".."}
        or "/" in value
        or "\\" in value
    ):
        raise ValueError("Invalid name")
    return value


class Group(BaseModel, extra="forbid"):
    kind: Literal["folder", "collection"]
    name: str = Field(min_length=1, max_length=255)


class CreateGroup(Group):
    normalize = field_validator("name")(_name)


class ChangeGroup(Group):
    # A null name explicitly dissolves the group, never its files.
    rename_to: str | None

    @field_validator("rename_to")
    @classmethod
    def normalize(cls, value: str | None) -> str | None:
        return _name(value) if value is not None else None


class Batch(BaseModel, extra="forbid"):
    action: Literal["move", "add", "remove", "webp"]
    ids: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(
        min_length=1, max_length=BATCH_SIZE
    )
    target: str | None = Field(default=None, min_length=1, max_length=255)

    @model_validator(mode="after")
    def check_batch(self):
        if len(set(self.ids)) != len(self.ids) or any("\0" in value for value in self.ids):
            raise ValueError("Invalid batch")
        if self.action in ("add", "remove") and not self.target:
            raise ValueError("Collection required")
        if self.action == "move" and "target" not in self.model_fields_set:
            raise ValueError("Specify a folder or null for the library root")
        if self.action == "webp" and self.target is not None:
            raise ValueError("Unexpected target")
        return self


def _insert(session: AsyncSession):
    return sqlite_insert if session.get_bind().dialect.name == "sqlite" else pg_insert


async def find_group(
    session: AsyncSession, kind: str, name: str, *, lock: bool = False
) -> MediaGroup | None:
    if "\0" in name:
        raise HTTPException(422, "invalid_name")
    q = select(MediaGroup).filter_by(kind=kind, name=name)
    return await session.scalar(q.with_for_update() if lock else q)


async def _legacy_folder(session: AsyncSession, name: str) -> bool:
    return bool(await session.scalar(select(Media.id).where(Media.folder == name).limit(1)))


async def target_id(session: AsyncSession, kind: str, name: str) -> str | None:
    group = await find_group(session, kind, name, lock=True)
    if group:
        return group.id
    # A folder from an older installation has no dedicated database row.
    if kind == "folder" and await _legacy_folder(session, name):
        return None
    raise HTTPException(404, "group_missing")


@router.get("/groups")
async def list_groups(session: Session, user: Reader) -> dict:
    folders = dict(
        (
            await session.execute(
                select(Media.folder, func.count())
                .where(Media.folder.is_not(None))
                .group_by(Media.folder)
            )
        ).all()
    )
    groups = await session.execute(
        select(MediaGroup, func.count(MediaCollectionItem.media_id))
        .outerjoin(MediaCollectionItem, MediaCollectionItem.collection_id == MediaGroup.id)
        .group_by(MediaGroup.id, MediaGroup.kind, MediaGroup.name)
        .order_by(MediaGroup.name)
    )
    collections = []
    for group, count in groups:
        if group.kind == "folder":
            folders.setdefault(group.name, 0)
        else:
            collections.append({"id": group.id, "name": group.name, "count": count})
    pending = await session.scalar(
        select(func.count())
        .select_from(Media)
        .outerjoin(MediaFingerprint, MediaFingerprint.media_id == Media.id)
        .where(MediaFingerprint.media_id.is_(None))
    )
    return {
        "folders": [{"name": name, "count": folders[name]} for name in sorted(folders)],
        "collections": collections,
        "unindexed": pending,
    }


async def _save_group(session: AsyncSession) -> None:
    try:
        await session.flush()
    except IntegrityError:
        raise HTTPException(409, "name_taken") from None


@router.post("/groups", status_code=201)
async def create_group(
    data: CreateGroup, request: Request, session: Session, user: Manager
) -> dict:
    if data.kind == "folder" and await _legacy_folder(session, data.name):
        raise HTTPException(409, "name_taken")
    group = MediaGroup(**data.model_dump())
    session.add(group)
    await _save_group(session)
    record_audit(session, user, "media.group.create", data.kind, group.id, ip=request_ip(request))
    return {"name": group.name}


@router.put("/groups")
async def change_group(
    data: ChangeGroup, request: Request, session: Session, user: Manager
) -> dict:
    group = await find_group(session, data.kind, data.name, lock=True)
    if not group and (data.kind != "folder" or not await _legacy_folder(session, data.name)):
        raise HTTPException(404, "group_missing")
    if data.rename_to == data.name:
        return {"name": data.name}
    if data.kind == "folder":
        if data.rename_to and await _legacy_folder(session, data.rename_to):
            raise HTTPException(409, "name_taken")
        await session.execute(
            update(Media).where(Media.folder == data.name).values(folder=data.rename_to)
        )
    if data.rename_to:
        if group:
            group.name = data.rename_to
        else:
            group = MediaGroup(kind=data.kind, name=data.rename_to)
            session.add(group)
    elif group:
        # Explicit as well as FK cascades: SQLite deployments may have FKs disabled.
        await session.execute(
            delete(MediaCollectionItem).where(MediaCollectionItem.collection_id == group.id)
        )
        await session.delete(group)
    await _save_group(session)
    action = "media.group.rename" if data.rename_to else "media.group.delete"
    record_audit(
        session, user, action, data.kind, group.id if group else None, ip=request_ip(request)
    )
    return {"name": data.rename_to}


def _sqlite_search(connection: Connection) -> None:
    if not connection.info.get("media_search"):
        connection.connection.create_function("media_fold", 1, lambda s: (s or "").casefold())
        connection.info["media_search"] = True


async def filters(
    session: AsyncSession,
    term: str,
    folder: str | None,
    collection: str | None,
):
    if any(value and "\0" in value for value in (term, folder, collection)):
        raise HTTPException(422, "Invalid search")
    criteria = []
    if folder is not None:
        criteria.append(Media.folder == folder if folder else Media.folder.is_(None))
    if collection:
        criteria.append(
            Media.id.in_(
                select(MediaCollectionItem.media_id)
                .join(MediaGroup, MediaCollectionItem.collection_id == MediaGroup.id)
                .where(MediaGroup.kind == "collection", MediaGroup.name == collection)
            )
        )
    if value := term.strip():
        columns = (Media.filename, Media.alt_text, Media.caption)
        if session.get_bind().dialect.name == "sqlite":
            await (await session.connection()).run_sync(_sqlite_search)
            criteria.append(
                or_(
                    *(
                        func.media_fold(c).contains(value.casefold(), autoescape=True)
                        for c in columns
                    )
                )
            )
        else:
            criteria.append(or_(*(c.icontains(value, autoescape=True) for c in columns)))
    return criteria


def duplicate_files():
    """Global groups, even if some matching uploads fall outside the current page/filter."""
    groups = (
        select(
            MediaFingerprint.digest,
            func.min(MediaFingerprint.media_id).label("key"),
            func.count().label("copies"),
        )
        .group_by(MediaFingerprint.digest)
        .having(func.count() > 1)
        .subquery()
    )
    return (
        select(MediaFingerprint.media_id, groups.c.key, groups.c.copies)
        .join(groups, groups.c.digest == MediaFingerprint.digest)
        .subquery()
    )


async def memberships(session: AsyncSession, ids: list[str]) -> dict[str, list[str]]:
    result = {}
    if ids:
        rows = await session.execute(
            select(MediaCollectionItem.media_id, MediaGroup.name)
            .join(MediaGroup, MediaGroup.id == MediaCollectionItem.collection_id)
            .where(MediaCollectionItem.media_id.in_(ids))
            .order_by(MediaGroup.name)
        )
        for media_id, name in rows:
            result.setdefault(media_id, []).append(name)
    return result


def _fingerprint(path: str, expected_size: int) -> str | None:
    try:
        root = get_settings().uploads_dir.resolve()
        source = Path(path).resolve(strict=True)
        if not source.is_relative_to(root) or not source.is_file() or expected_size > MAX_FILE_SIZE:
            return None
        with source.open("rb") as stream:
            content = stream.read(MAX_FILE_SIZE + 1)
        if len(content) == expected_size:
            return hashlib.sha256(content).hexdigest()
    except (OSError, ValueError, RuntimeError):
        pass
    return None


@router.post("/scan")
async def index_old_files(
    session: Session, user: Manager, after: str = Query("", max_length=100)
) -> dict:
    """Hash legacy uploads in bounded batches, advancing past inaccessible originals."""
    if "\0" in after:
        raise HTTPException(422, "Invalid cursor")
    rows = (
        await session.execute(
            select(Media.id, Media.storage_path, Media.size)
            .outerjoin(MediaFingerprint, MediaFingerprint.media_id == Media.id)
            .where(MediaFingerprint.media_id.is_(None), Media.id > after)
            .order_by(Media.id)
            .limit(BATCH_SIZE + 1)
        )
    ).all()
    await session.commit()
    digests = {}
    for row in rows[:BATCH_SIZE]:
        value = await asyncio.to_thread(_fingerprint, row.storage_path, row.size)
        if value:
            digests[row.id] = value
    if digests:
        # The originals may have been deleted while their bytes were being read.
        live_ids = await session.scalars(
            select(Media.id).where(Media.id.in_(digests)).order_by(Media.id).with_for_update()
        )
        values = [{"media_id": key, "digest": digests[key]} for key in live_ids]
        if values:
            await session.execute(
                _insert(session)(MediaFingerprint).values(values).on_conflict_do_nothing()
            )
    return {
        "after": rows[BATCH_SIZE - 1].id if len(rows) > BATCH_SIZE else None,
        "scanned": min(len(rows), BATCH_SIZE),
        "skipped": min(len(rows), BATCH_SIZE) - len(digests),
    }


@router.post("/batch")
async def batch(
    data: Batch, request: Request, background: BackgroundTasks, session: Session, user: Writer
) -> dict:
    collection_id = None
    if data.target:
        kind = "folder" if data.action == "move" else "collection"
        collection_id = await target_id(session, kind, data.target)
    files = list(
        await session.scalars(
            select(Media).where(Media.id.in_(data.ids)).order_by(Media.id).with_for_update()
        )
    )
    if len(files) != len(data.ids):
        raise HTTPException(404, "media_missing")
    for item in files:
        ensure_can_modify(user, item)

    skipped = []
    if data.action == "webp":
        await session.commit()  # encoding runs without holding any row locks
        for item in files:
            if item.mime_type not in FORMATS or not await generate_variants(
                item.id, invalidate=False, refresh=True
            ):
                skipped.append(item.id)
        if len(skipped) < len(files) and theme_enabled():
            job = enqueue(session, "theme", action="tag", value=CACHE_TAG)
            background.add_task(deliver_background, job)
    elif data.action == "move":
        for item in files:
            if item.folder != data.target:
                item.folder = data.target
                await emit_media_event(session, background, WebhookEvent.MEDIA_UPDATED, item)
    elif data.action == "add":
        values = [{"media_id": key, "collection_id": collection_id} for key in data.ids]
        await session.execute(
            _insert(session)(MediaCollectionItem).values(values).on_conflict_do_nothing()
        )
    else:
        await session.execute(
            delete(MediaCollectionItem).where(
                MediaCollectionItem.media_id.in_(data.ids),
                MediaCollectionItem.collection_id == collection_id,
            )
        )
    processed = len(files) - len(skipped)
    record_audit(
        session,
        user,
        "media.batch." + data.action,
        "media",
        None,
        {"ids": data.ids, "processed": processed},
        ip=request_ip(request),
    )
    return {"processed": processed, "skipped": skipped}
