"""GraphQL request context: the same authentication semantics as the REST API"""

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.session import get_session
from app.security.auth import _get_current_principal, bearer_scheme


async def get_graphql_context(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_api_key: str | None = Header(None, alias="X-API-Key"),
) -> dict:
    """Per-request context: database session, settings and the principal.

    Mirrors get_current_user_optional exactly (it delegates to the same
    _get_current_principal): anonymous requests carry principal=None, while
    invalid or expired credentials raise 401 from inside the dependency —
    never a silent downgrade to anonymous. The session comes from the same
    get_session dependency as the REST endpoints, so its lifetime is the
    request: it is committed/rolled back and closed by FastAPI.
    """
    principal = await _get_current_principal(
        credentials, x_api_key, session, settings, required=False
    )
    return {
        "request": request,
        "session": session,
        "settings": settings,
        "principal": principal,
    }
