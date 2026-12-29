"""Private raster validation and transactional promotion of selected draft images."""

import base64
import hashlib
import io
import re
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import BackgroundTasks, HTTPException
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.webhooks import WebhookEvent
from app.db.core_models import Media
from app.db.models.media_library import MediaFingerprint
from app.security.auth import TokenData
from app.services import transfer_stage as stage
from app.services.events import emit_media_event
from app.services.media_variants import FORMATS, generate_variants

MAX_BYTES = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_COUNT = 100
MAX_PIXELS = 25_000_000
TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}
PRIVATE_IMG = re.compile(r'<img src="(/api/transfer/stage/[a-f0-9]{32}/media/[a-f0-9]{64})"')


@dataclass(frozen=True)
class Picture:
    data: bytes
    digest: str
    info: dict[str, Any]


def clean(data: bytes, mime: str) -> Picture:
    """Allow a single raster only and reconstruct it without metadata or appended payloads."""
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "too_large")
    try:
        with Image.open(io.BytesIO(data), formats=list(TYPES)) as original:
            kind = original.format or ""
            if (
                mime != TYPES[kind]
                or original.width * original.height > MAX_PIXELS
                or getattr(original, "is_animated", False)
            ):
                raise ValueError
            # Preserve orientation and transparency. Do not copy EXIF, comments or ICC profiles.
            oriented = ImageOps.exif_transpose(original)
            alpha = "A" in oriented.getbands() or "transparency" in oriented.info
            pixels = oriented.convert("RGBA" if alpha and kind != "JPEG" else "RGB")
            pixels.info.clear()
            output = io.BytesIO()
            pixels.save(
                output, format=kind, **({"quality": 92} if kind in ("JPEG", "WEBP") else {})
            )
            raw = output.getvalue()
    except (
        OSError,
        ValueError,
        TypeError,
        SyntaxError,
        KeyError,
        IndexError,
        OverflowError,
        Image.DecompressionBombError,
    ) as exc:
        raise HTTPException(422, "invalid_media") from exc
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "too_large")
    return Picture(
        raw,
        hashlib.sha256(raw).hexdigest(),
        {"mime": mime, "width": pixels.width, "height": pixels.height, "size": len(raw)},
    )


def url(identifier: str, digest: str) -> str:
    return f"/api/transfer/stage/{identifier}/media/{digest}"


def allowed(state: stage.State) -> frozenset[str]:
    return frozenset(url(state["id"], digest) for digest in state.get("images", {}))


def add(state: stage.State, image: Picture, fields: dict[str, str]) -> str:
    if image.digest not in state["images"]:
        if len(state["images"]) >= MAX_COUNT or state["size"] + len(image.data) > MAX_TOTAL:
            raise HTTPException(413, "transfer_limit")
        state["size"] += len(image.data)
        state["images"][image.digest] = image.info
        fields["picture:" + image.digest] = base64.b64encode(image.data).decode("ascii")
    return url(state["id"], image.digest)


async def load(owner: str, identifier: str, digest: str) -> bytes:
    encoded = await stage.private(owner, identifier, "picture:" + digest)
    data = base64.b64decode(encoded)
    if hashlib.sha256(data).hexdigest() != digest:
        raise HTTPException(422, "invalid_media")
    return data


def _matches(path: Path, digest: str, size: int) -> bool:
    try:
        return (
            path.is_file()
            and path.stat().st_size == size
            and hashlib.sha256(path.read_bytes()).hexdigest() == digest
        )
    except OSError:
        return False


async def promote(
    session: AsyncSession,
    user: TokenData,
    state: stage.State,
    rows: list[dict[str, Any]],
    background: BackgroundTasks,
    *,
    prepared: dict[str, Picture] | None = None,
) -> tuple[dict[str, str], dict[Path, bytes]]:
    """Only promote references emitted by the HTML sanitizer in the selected batch."""
    from app.api.media import generate_unique_filename, get_upload_dir

    paths = {src for row in rows for src in PRIVATE_IMG.findall(row["fields"]["body"])}
    if not paths:
        return {}, {}
    if not user.can("media:write:own") or not paths.issubset(allowed(state)):
        raise HTTPException(403, "forbidden")
    replacements: dict[str, str] = {}
    pending: dict[Path, bytes] = {}
    root = get_upload_dir().resolve()
    for src in sorted(paths):
        digest = src.rsplit("/", 1)[1]
        info = state["images"][digest]
        query = (
            select(Media)
            .join(MediaFingerprint, MediaFingerprint.media_id == Media.id)
            .where(
                MediaFingerprint.digest == digest,
                Media.mime_type == info["mime"],
                Media.url.startswith("/uploads/"),
            )
            .order_by(Media.created_at, Media.id)
        )
        if not user.can("media:read"):
            query = query.where(Media.uploaded_by == user.user_id)
        existing = await session.scalar(query.limit(1))
        if existing:
            path = Path(existing.storage_path).resolve()
            if (
                path.is_relative_to(root)
                and existing.url == "/uploads/" + path.relative_to(root).as_posix()
                and re.fullmatch(r"/uploads/[\w./-]+", existing.url) is not None
                and await run_in_threadpool(_matches, path, digest, info["size"])
            ):
                replacements[src] = existing.url
                continue
        data = (
            prepared[digest].data
            if prepared is not None
            else await load(user.user_id, state["id"], digest)
        )
        extension = info["mime"].split("/")[1]
        name = generate_unique_filename(f"image.{extension}")
        pending[root / name] = data
        image = Media(
            id=str(uuid4()),
            filename=name,
            mime_type=info["mime"],
            size=len(data),
            storage_path=str(root / name),
            url="/uploads/" + name,
            width=info["width"],
            height=info["height"],
            uploaded_by=user.user_id,
        )
        session.add(image)
        await session.flush()
        session.add(MediaFingerprint(media_id=image.id, digest=digest))
        if image.mime_type in FORMATS:
            background.add_task(generate_variants, image.id)
        await emit_media_event(session, background, WebhookEvent.MEDIA_UPLOADED, image)
        replacements[src] = image.url
    for row in rows:
        row["fields"]["body"] = PRIVATE_IMG.sub(
            lambda m: '<img src="' + replacements[m[1]] + '"', row["fields"]["body"]
        )
    return replacements, pending


async def commit(session: AsyncSession, pending: dict[Path, bytes]) -> None:
    """Write only after all draft checks and hooks. Clean up on a failed commit."""
    from app.api.media import _stage_file

    await session.flush()
    with ExitStack() as cleanup:
        for path, data in pending.items():
            _stage_file(cleanup, path, data)
        await session.commit()
        cleanup.pop_all()
