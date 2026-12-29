"""Guard removal of demo records independently of the editable starter files."""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.content import delete_content
from app.db.core_models import Content
from app.db.models.comment import Comment
from app.db.models.content_transfer import ImportedSource, SandboxEntry
from app.db.models.editor_tools import Discussion
from app.db.models.editorial import EditorialRevision
from app.db.models.translation import ContentTranslation
from app.db.session import get_session
from app.security.auth import TokenData, bearer_token, require_human_user, require_permission
from app.services.deletion_impact import deletion_impact

router = APIRouter()
STARTER_TYPES = {"agency": "service", "journal": "article", "catalog": "product"}


class DemoReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    starter: Literal["agency", "journal", "catalog"]
    kind: Literal["landing", "service", "article", "product"]
    slug: str = Field(min_length=1, max_length=255)
    id: str = Field(min_length=1, max_length=80)
    translations: list[str] = Field(max_length=9)


@router.post(
    "/remove-demo",
    status_code=204,
    dependencies=[Depends(require_human_user), Depends(require_permission("translations:delete"))],
)
async def remove_demo(
    receipt: DemoReceipt,
    background: BackgroundTasks,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_permission("content:delete")),
    token: str | None = Depends(bearer_token),
) -> None:
    """Delete only the exact, untouched source and translations created by the installer."""
    # SQLite ignores FOR UPDATE. Acquire its writer lock before checking the
    # receipt, without firing ORM timestamp/version callbacks.
    if session.get_bind().dialect.name == "sqlite":
        await session.execute(
            text("UPDATE content SET version = version WHERE id = :id"), {"id": receipt.id}
        )
    source = await session.scalar(select(Content).filter_by(id=receipt.id).with_for_update())
    if source is None:
        raise HTTPException(404, detail={"code": "demo_missing"})

    changed = HTTPException(409, detail={"code": "demo_changed"})
    if (
        receipt.kind not in ("landing", STARTER_TYPES[receipt.starter])
        or source.content_type_id != receipt.kind
        or source.slug != receipt.slug
        or (source.meta or {}).get("mdhaps_starter") != receipt.starter
        or source.version != 1
        or source.status != "published"
    ):
        raise changed

    # A translation has its own version. Include inactive languages and
    # compare IDs to catch replacements at the same locale and version.
    translations = list(
        await session.scalars(
            select(ContentTranslation).filter_by(content_id=source.id).with_for_update()
        )
    )
    if sorted(row.id for row in translations) != sorted(receipt.translations) or any(
        row.version != 1 or row.status != "published" for row in translations
    ):
        raise changed
    for model in (EditorialRevision, Discussion, Comment, SandboxEntry, ImportedSource):
        if await session.scalar(select(model.content_id).filter_by(content_id=source.id).limit(1)):
            raise changed
    impact = await deletion_impact(session, source.id, source.content_type_id, forms_page=1)
    if impact["forms_total"]:
        raise changed

    # Use the same hooks, audit log, optimistic lock and events as DELETE.
    await delete_content(receipt.kind, receipt.slug, background, request, 1, session, user, token)
