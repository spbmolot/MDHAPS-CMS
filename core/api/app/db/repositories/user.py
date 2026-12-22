"""User repository"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.core_models import User
from app.db.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Repository for User model"""

    def __init__(self, session: AsyncSession):
        super().__init__(User, session)

    async def get_by_email(self, email: str) -> User | None:
        """Get user by email"""
        result = await self.session.execute(
            select(User).options(selectinload(User.role)).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        """Get user by username"""
        result = await self.session.execute(
            select(User).options(selectinload(User.role)).where(User.username == username)
        )
        return result.scalar_one_or_none()

    async def get_by_id_with_role(self, id: str) -> User | None:
        """Get user by ID with role loaded"""
        result = await self.session.execute(
            select(User).options(selectinload(User.role)).where(User.id == id)
        )
        return result.scalar_one_or_none()

    async def email_exists(self, email: str) -> bool:
        """Check if email exists"""
        result = await self.session.execute(select(User.id).where(User.email == email))
        return result.scalar_one_or_none() is not None

    async def username_exists(self, username: str) -> bool:
        """Check if username exists"""
        result = await self.session.execute(select(User.id).where(User.username == username))
        return result.scalar_one_or_none() is not None
