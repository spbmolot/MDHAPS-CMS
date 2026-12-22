"""Media API endpoints"""

import asyncio
import hashlib
import shutil
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import media_library
from app.api.media_library import MAX_FILE_SIZE, ensure_can_modify
from app.config import get_settings
from app.core.logging import get_logger
from app.core.webhooks import WebhookEvent
from app.db.core_models import Media
from app.db.models.media_library import MediaCollectionItem, MediaFingerprint, MediaGroup
from app.db.repositories.media import MediaRepository
from app.db.session import get_session
from app.security.auth import (
    TokenData,
    require_permission,
)
from app.services.events import emit_media_event
from app.services.media_variants import (
    CACHE_TAG,
    FORMATS,
    VARIANT_FOLDER,
    dimensions,
    generate_variants,
    remove_variants,
)
from app.services.sync_jobs import deliver_background, enqueue, theme_enabled

logger = get_logger(__name__)
router = APIRouter()
router.include_router(media_library.router)

# Allowed MIME types
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp", "image/svg+xml"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/webm", "video/ogg"}
ALLOWED_DOCUMENT_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_TYPES = ALLOWED_IMAGE_TYPES | ALLOWED_VIDEO_TYPES | ALLOWED_DOCUMENT_TYPES


class FocalPoint(BaseModel, extra="forbid"):
    """Relative coordinates, measured from the top left after EXIF rotation."""

    x: float = Field(ge=0, le=1, strict=True, allow_inf_nan=False)
    y: float = Field(ge=0, le=1, strict=True, allow_inf_nan=False)


class ImageVariant(BaseModel):
    url: str
    width: int
    height: int
    size: int
    mime_type: str


class ImageMetadata(BaseModel):
    width: int | None
    height: int | None
    focal_point: FocalPoint | None
    variants: list[ImageVariant]


class MediaResponse(ImageMetadata):
    """Schema for media response"""

    id: str
    filename: str
    mime_type: str
    size: int
    url: str
    folder: str | None
    alt_text: str | None
    caption: str | None
    uploaded_by: str
    created_at: datetime
    updated_at: datetime


class MediaListResponse(BaseModel):
    """Schema for paginated media list"""

    items: list[MediaResponse]
    total: int
    page: int
    limit: int
    pages: int
    duplicate_groups: dict[str, dict] = Field(default_factory=dict)
    collections: dict[str, list[str]] = Field(default_factory=dict)


class MediaUpdate(BaseModel):
    """Schema for updating media"""

    alt_text: str | None = None
    caption: str | None = None
    folder: str | None = None
    focal_point: FocalPoint | None = None


def media_to_response(media: Media) -> MediaResponse:
    """Convert Media model to response schema"""
    return MediaResponse(
        id=media.id,
        filename=media.filename,
        mime_type=media.mime_type,
        size=media.size,
        url=media.url,
        folder=media.folder,
        alt_text=media.alt_text,
        caption=media.caption,
        width=media.width,
        height=media.height,
        uploaded_by=media.uploaded_by,
        focal_point=media.focal_point,
        variants=media.variants,
        created_at=media.created_at,
        updated_at=media.updated_at,
    )


require_media_read_or_user = require_permission("media:read")
require_media_write_or_contributor = require_permission("media:write:own")


def get_upload_dir() -> Path:
    """Get upload directory path (the same one main.py serves at /uploads)"""
    upload_path = get_settings().uploads_dir
    upload_path.mkdir(parents=True, exist_ok=True)
    return upload_path


def sanitize_folder_name(folder: str | None) -> str | None:
    """Sanitize folder name to prevent path traversal"""
    if not folder:
        return None
    # Remove path traversal characters
    sanitized = folder.replace("..", "").replace("/", "").replace("\\", "")
    sanitized = sanitized.strip(".")
    if not sanitized:
        return None
    if "\0" in sanitized or ":" in sanitized or sanitized.casefold() == VARIANT_FOLDER:
        raise HTTPException(status_code=400, detail="Invalid upload folder")
    return sanitized


def _local_path(path: Path) -> Path:
    root = get_settings().uploads_dir.resolve()
    try:
        resolved = path.resolve()
        if resolved.is_relative_to(root) and resolved != root and not path.is_symlink():
            return resolved
    except (OSError, RuntimeError, ValueError):
        pass
    raise HTTPException(409, "Invalid upload path")


def _unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Could not remove media file", filename=path.name)


def _stage_file(cleanup: ExitStack, path: Path, source: bytes | Path) -> None:
    """Own only newly created files and keep them once the DB transaction succeeds."""
    target = _local_path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            cleanup.callback(_unlink, target)
            if isinstance(source, bytes):
                output.write(source)
            else:
                with source.open("rb") as original:
                    shutil.copyfileobj(original, output)
    except OSError as exc:
        raise HTTPException(500, "Failed to save file") from exc


def generate_unique_filename(original_filename: str) -> str:
    """Generate unique filename preserving extension"""
    ext = Path(original_filename).suffix.lower()
    unique_id = uuid4().hex[:12]
    timestamp = datetime.now().strftime("%Y%m%d")
    return f"{timestamp}_{unique_id}{ext}"


@router.get("/variants", response_model=dict[str, ImageMetadata])
async def get_image_variants(
    url: list[str] = Query(..., min_length=1, max_length=50),
    session: AsyncSession = Depends(get_session),
) -> dict[str, ImageMetadata]:
    """Public image layout data for known upload paths. Never fetch remote URLs."""
    if any(not path.startswith("/uploads/") or len(path) > 500 for path in url):
        raise HTTPException(status_code=422, detail="Expected a local /uploads/ URL")
    rows = await session.execute(
        select(Media.url, Media.width, Media.height, Media.focal_point, Media.variants).where(
            Media.url.in_(url), Media.mime_type.in_(ALLOWED_IMAGE_TYPES)
        )
    )
    return {row.url: ImageMetadata.model_validate(row, from_attributes=True) for row in rows}


@router.get("", response_model=MediaListResponse)
async def get_media_list(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    folder: str | None = Query(None, max_length=255),
    collection: str | None = Query(None, max_length=255),
    q: str = Query("", max_length=255),
    duplicates: bool = False,
    mime_type: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_media_read_or_user),
) -> MediaListResponse:
    """Get paginated media list"""
    skip = (page - 1) * limit

    criteria = await media_library.filters(session, q, folder, collection)
    types = {
        "image": ALLOWED_IMAGE_TYPES,
        "video": ALLOWED_VIDEO_TYPES,
        "document": ALLOWED_DOCUMENT_TYPES,
    }
    if mime_type in types:
        criteria.append(Media.mime_type.in_(types[mime_type]))

    groups = {}
    query = select(Media).where(*criteria)
    if duplicates:
        matches = media_library.duplicate_files()
        query = query.join(matches, matches.c.media_id == Media.id)
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    if duplicates:
        query = query.add_columns(matches.c.key, matches.c.copies).order_by(matches.c.key)
    result = await session.execute(
        query.order_by(Media.created_at.desc(), Media.id).offset(skip).limit(limit)
    )
    items = []
    for row in result:
        items.append(row[0])
        if duplicates:
            groups[row[0].id] = {"key": row.key, "copies": row.copies}

    return MediaListResponse(
        items=[media_to_response(item) for item in items],
        total=total,
        page=page,
        limit=limit,
        pages=(total + limit - 1) // limit if total > 0 else 0,
        duplicate_groups=groups,
        collections=await media_library.memberships(session, [item.id for item in items]),
    )


@router.get("/{media_id}", response_model=MediaResponse)
async def get_media_by_id(
    media_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_media_read_or_user),
) -> MediaResponse:
    """Get media by ID"""
    media_repo = MediaRepository(session)
    media = await media_repo.get_by_id(media_id)

    if not media:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media not found",
        )

    return media_to_response(media)


@router.post("/upload", response_model=MediaResponse, status_code=status.HTTP_201_CREATED)
async def upload_media(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    folder: str | None = Form(None),
    library_folder: str | None = Form(None, max_length=255),
    collection: str | None = Form(None, max_length=255),
    alt_text: str | None = Form(None),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_media_write_or_contributor),
) -> MediaResponse:
    """Upload a media file"""
    # Validate file type
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{file.content_type}' not allowed. Allowed types: images, videos, PDFs",
        )

    # Validate file extension matches MIME type
    original_filename = file.filename or "unnamed"
    ext = Path(original_filename).suffix.lower()
    ext_to_mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".svg": "image/svg+xml",
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".ogv": "video/ogg",
        ".pdf": "application/pdf",
        ".doc": "application/msword",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
    # The stored file keeps this extension and is served by it, so an unknown
    # extension (e.g. ".html" claimed as image/png) must be rejected outright.
    if ext_to_mime.get(ext) != file.content_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '{ext}' does not match claimed MIME type '{file.content_type}'",
        )

    # Read file content
    content = await file.read(MAX_FILE_SIZE + 1)
    file_size = len(content)

    # Validate file size
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)} MB",
        )

    # Keep the legacy physical folder API. Library groups do not change public URLs.
    if library_folder and folder:
        raise HTTPException(422, "Conflicting upload folders")
    if library_folder:
        await media_library.target_id(session, "folder", library_folder)
    collection_id = None
    if collection:
        collection_id = await media_library.target_id(session, "collection", collection)

    # Generate unique filename
    unique_filename = generate_unique_filename(original_filename)

    # Sanitize folder and determine storage path
    safe_folder = sanitize_folder_name(folder)
    upload_dir = get_upload_dir()
    if safe_folder:
        folder_path = upload_dir / safe_folder
        storage_path = folder_path / unique_filename
        relative_path = f"{safe_folder}/{unique_filename}"
    else:
        storage_path = upload_dir / unique_filename
        relative_path = unique_filename

    with ExitStack() as cleanup:
        _stage_file(cleanup, storage_path, content)

        # Get image dimensions if applicable
        width, height = await asyncio.to_thread(dimensions, storage_path, file.content_type)

        # Create media record
        media_id = str(uuid4())
        media = Media(
            id=media_id,
            filename=original_filename,
            mime_type=file.content_type,
            size=file_size,
            storage_path=str(storage_path),
            url=f"/uploads/{relative_path}",
            folder=library_folder or safe_folder,
            alt_text=alt_text,
            width=width,
            height=height,
            uploaded_by=current_user.user_id,
        )

        session.add(media)
        await session.flush()
        await session.refresh(media)
        session.add(MediaFingerprint(media_id=media.id, digest=hashlib.sha256(content).hexdigest()))
        if collection_id:
            session.add(MediaCollectionItem(collection_id=collection_id, media_id=media.id))

        if width and height and file.content_type in FORMATS:
            background.add_task(generate_variants, media.id)
        await emit_media_event(session, background, WebhookEvent.MEDIA_UPLOADED, media)
        result = media_to_response(media)
        await session.commit()
        cleanup.pop_all()
        return result


@router.put("/{media_id}", response_model=MediaResponse)
async def update_media(
    media_id: str,
    data: MediaUpdate,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_media_write_or_contributor),
) -> MediaResponse:
    """Update media metadata"""
    media = await session.get(Media, media_id, with_for_update=True)

    if not media:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media not found",
        )
    ensure_can_modify(current_user, media)

    if "focal_point" in data.model_fields_set:
        if data.focal_point is not None and media.mime_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=422, detail="Only images support a focal point")
        media.focal_point = data.focal_point.model_dump() if data.focal_point else None

    if data.alt_text is not None:
        media.alt_text = data.alt_text

    if data.caption is not None:
        media.caption = data.caption

    original = None
    with ExitStack() as cleanup:
        if data.folder is not None:
            # Legacy clients request a physical move. Keep the original until commit.
            old_path = _local_path(Path(media.storage_path))
            safe_folder = sanitize_folder_name(data.folder)
            relative = Path(safe_folder or "") / old_path.name
            new_path = _local_path(get_upload_dir() / relative)
            if old_path != new_path:
                _stage_file(cleanup, new_path, old_path)
                original = old_path
                media.storage_path = str(new_path)
                media.url = f"/uploads/{relative.as_posix()}"
            media.folder = safe_folder

        changed = session.is_modified(media)
        await session.flush()
        await session.refresh(media)
        if changed:
            if "focal_point" in data.model_fields_set or data.folder is not None:
                if theme_enabled():
                    background.add_task(
                        deliver_background, enqueue(session, "theme", action="tag", value=CACHE_TAG)
                    )
            await emit_media_event(session, background, WebhookEvent.MEDIA_UPDATED, media)

        result = media_to_response(media)
        if original is not None:
            await session.commit()
            cleanup.pop_all()
            _unlink(original)
        return result


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(
    media_id: str,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_media_write_or_contributor),
) -> None:
    """Delete media file"""
    media = await session.get(Media, media_id, with_for_update=True)

    if not media:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media not found",
        )
    ensure_can_modify(current_user, media)

    file_path = _local_path(Path(media.storage_path))
    # Delete from database
    await emit_media_event(session, background, WebhookEvent.MEDIA_DELETED, media)
    await session.execute(
        delete(MediaCollectionItem).where(MediaCollectionItem.media_id == media_id)
    )
    await session.execute(delete(MediaFingerprint).where(MediaFingerprint.media_id == media_id))
    await session.delete(media)
    if media.mime_type in ALLOWED_IMAGE_TYPES:
        background.add_task(remove_variants, media_id)
        if theme_enabled():
            background.add_task(
                deliver_background, enqueue(session, "theme", action="tag", value=CACHE_TAG)
            )
    await session.commit()
    _unlink(file_path)


@router.get("/folders/list")
async def list_folders(
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_media_read_or_user),
) -> list[str]:
    """Get list of all folders"""
    result = await session.execute(select(Media.folder).where(Media.folder.isnot(None)).distinct())
    folders = [row[0] for row in result.all() if row[0]]
    named = await session.scalars(select(MediaGroup.name).filter_by(kind="folder"))
    return sorted(set(folders).union(named))
