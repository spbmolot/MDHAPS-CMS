"""Manual theme cache revalidation (content changes revalidate automatically)"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.services.sync_jobs import deliver_manual_theme
from app.security.auth import TokenData, require_permission

router = APIRouter()


class TagRequest(BaseModel):
    tag: str = Field(..., min_length=1, max_length=255)


class PathRequest(BaseModel):
    path: str = Field(..., pattern=r"^/", max_length=1000)


class ContentRequest(BaseModel):
    content_type: str = Field(..., min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=255)


class RevalidateResponse(BaseModel):
    revalidated: list[str]
    failed: list[str] = Field(default_factory=list)


def _require_configured(settings: Settings) -> None:
    if not settings.theme_revalidate_url or not settings.revalidate_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Theme revalidation is not configured (THEME_REVALIDATE_URL, REVALIDATE_SECRET)",
        )


async def _send(action: str, **payload) -> RevalidateResponse:
    # Failure responses roll back a request-scoped session. Keep the durable
    # retry independent of it, even if the HTTP client disconnects.
    result = await deliver_manual_theme(action, **payload)
    if result is None or result.failed:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"revalidated": result.revalidated if result else [],
                    "failed": result.failed if result else [], "queued": True},
        )
    return RevalidateResponse(revalidated=result.revalidated)


@router.post("/tag", response_model=RevalidateResponse)
async def revalidate_tag(
    data: TagRequest,
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("cache:revalidate")),
) -> RevalidateResponse:
    _require_configured(settings)
    return await _send("tag", value=data.tag)


@router.post("/path", response_model=RevalidateResponse)
async def revalidate_path(
    data: PathRequest,
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("cache:revalidate")),
) -> RevalidateResponse:
    _require_configured(settings)
    return await _send("path", value=data.path)


@router.post("/content", response_model=RevalidateResponse)
async def revalidate_content(
    data: ContentRequest,
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("cache:revalidate")),
) -> RevalidateResponse:
    _require_configured(settings)
    return await _send("content", content_type=data.content_type, slug=data.slug)


@router.post("/all", response_model=RevalidateResponse)
async def revalidate_all(
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("cache:revalidate")),
) -> RevalidateResponse:
    _require_configured(settings)
    return await _send("all")
