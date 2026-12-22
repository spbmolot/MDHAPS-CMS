"""FastAPI dependency injection utilities"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.session import get_session

# Settings dependency
SettingsDep = Annotated[Settings, Depends(get_settings)]

# Database session dependency
SessionDep = Annotated[AsyncSession, Depends(get_session)]
