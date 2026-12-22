"""Background WebP previews. Preserve the original URL, bytes and animation."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from uuid import UUID, uuid4

from PIL import Image, ImageOps
from sqlalchemy import select, update

from app.config import get_settings
from app.core.logging import get_logger
from app.db.core_models import Media
from app.db.session import get_session_context
from app.services.sync_jobs import deliver_background, enqueue, theme_enabled

logger = get_logger(__name__)

FORMATS = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/gif": "GIF",
    "image/webp": "WEBP",
}
WIDTHS = (320, 640, 1024, 1600)
MAX_PIXELS = 24_000_000
VARIANT_FOLDER = "_variants"
CACHE_TAG = "media-variants"
# Bound decoded-image memory per API process. Queued jobs hold only paths.
_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="media-variants")


def dimensions(path: Path, mime_type: str) -> tuple[int | None, int | None]:
    """Read the header only, matching browser dimensions after EXIF rotation."""
    if mime_type not in FORMATS:
        return None, None
    try:
        with Image.open(path, formats=[FORMATS[mime_type]]) as image:
            if image.width * image.height > MAX_PIXELS:
                return None, None
            if image.getexif().get(274) in (5, 6, 7, 8):
                return image.height, image.width
            return image.size
    except Exception:
        # Old installations accept opaque files with a recognised extension.
        # Never run an unrecognised file through the resize pipeline.
        return None, None


def _destination(media_id: str) -> Path:
    root = get_settings().uploads_dir.resolve()
    folder = root / VARIANT_FOLDER / str(UUID(media_id))
    if folder.resolve() != folder:
        raise ValueError("Invalid variant directory")
    return folder


def _remove_files(directory: Path) -> None:
    if not directory.exists():
        return
    for path in directory.glob("*.webp"):
        if path.stem.isdecimal():
            path.unlink(missing_ok=True)
    if not any(directory.iterdir()):
        directory.rmdir()


def remove_variants(media_id: str) -> None:
    """Delete generated files only, without trusting URLs stored in JSON."""
    try:
        _remove_files(_destination(media_id))
    except (OSError, ValueError):
        logger.warning("Could not remove media variants", media_id=media_id)


def _encode(media_id: str, path: Path, mime_type: str) -> tuple[int, int, list[dict]] | None:
    if not path.resolve().is_relative_to(get_settings().uploads_dir.resolve()):
        return None
    directory = _destination(media_id)
    variants = []
    with Image.open(path, formats=[FORMATS[mime_type]]) as source:
        if source.width * source.height > MAX_PIXELS or getattr(source, "is_animated", False):
            return None
        # Correct camera rotation before measuring and avoid copying private EXIF/GPS.
        ImageOps.exif_transpose(source, in_place=True)
        mode = "RGBA" if source.has_transparency_data else "RGB"
        with source.convert(mode) as image, ExitStack() as cleanup:
            image.info.clear()
            directory.mkdir(parents=True, exist_ok=True)
            widths = set()
            staged = []
            for target in WIDTHS:
                # Upright panoramas can be much taller than their nominal width.
                scale = min(1.0, target / image.width, 2400 / image.height)
                width = max(1, round(image.width * scale))
                height = max(1, round(image.height * scale))
                if width in widths:
                    continue
                widths.add(width)
                output = directory / f"{width}.webp"
                pending = output.with_suffix(f".{uuid4().hex}.tmp")
                cleanup.callback(pending.unlink, missing_ok=True)
                with image.resize((width, height), Image.Resampling.LANCZOS) as resized:
                    resized.save(pending, format="WEBP", quality=82, method=4)
                staged.append((pending, output))
                variants.append(
                    {
                        "url": f"/uploads/{VARIANT_FOLDER}/{directory.name}/{output.name}",
                        "width": width,
                        "height": height,
                        "size": pending.stat().st_size,
                        "mime_type": "image/webp",
                    }
                )
            # Only publish the new files once every requested size has encoded.
            for pending, output in staged:
                pending.replace(output)
            return image.width, image.height, variants


async def generate_variants(
    media_id: str, *, invalidate: bool = True, refresh: bool = False
) -> bool:
    """Run after commit. An unreadable file or failed codec never breaks an upload."""
    try:
        # Do not keep a connection open while decoding or waiting for a worker.
        async with get_session_context() as session:
            row = await session.get(Media, media_id)
            if not row or row.mime_type not in FORMATS or (row.variants and not refresh):
                return False
            path, mime = Path(row.storage_path), row.mime_type

        result = await asyncio.get_running_loop().run_in_executor(
            _workers, _encode, media_id, path, mime
        )
        if result is None:
            return False
        width, height, variants = result
        async with get_session_context() as session:
            # A concurrent delete wins. Metadata edits (focal point, alt text)
            # are independent and a folder move does not move the variants.
            saved = await session.execute(
                update(Media)
                .where(Media.id == media_id)
                .values(width=width, height=height, variants=variants)
            )
            job = None
            if invalidate and saved.rowcount and theme_enabled():
                job = enqueue(session, "theme", action="tag", value=CACHE_TAG)
            await session.commit()
            if not saved.rowcount:
                remove_variants(media_id)
                return False
    except Exception:
        logger.warning("Media preview unavailable", media_id=media_id, exc_info=True)
        if not refresh:
            remove_variants(media_id)
        return False
    if job:
        await deliver_background(job)
    return True


async def backfill() -> int:
    """Process older uploads in small batches, in a separate CLI process."""
    count = 0
    cursor = ""
    while True:
        async with get_session_context() as session:
            batch = (
                await session.execute(
                    select(Media.id, Media.variants)
                    .where(Media.mime_type.in_(FORMATS), Media.id > cursor)
                    .order_by(Media.id)
                    .limit(100)
                )
            ).all()
        if not batch:
            break
        for cursor, variants in batch:
            if not variants and await generate_variants(cursor, invalidate=False):
                count += 1
    if count and theme_enabled():
        async with get_session_context() as session:
            job = enqueue(session, "theme", action="tag", value=CACHE_TAG)
            await session.commit()
        await deliver_background(job)
    return count
