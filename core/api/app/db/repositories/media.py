"""Media repository"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.core_models import Media
from app.db.repositories.base import BaseRepository


class MediaRepository(BaseRepository[Media]):
    """Repository for Media model"""

    def __init__(self, session: AsyncSession):
        super().__init__(Media, session)

    async def get_by_folder(
        self, folder: str | None = None, skip: int = 0, limit: int = 100
    ) -> list[Media]:
        """Get media by folder"""
        query = select(Media).options(selectinload(Media.uploader))

        if folder:
            query = query.where(Media.folder == folder)
        else:
            query = query.where(Media.folder.is_(None))

        query = query.order_by(Media.created_at.desc()).offset(skip).limit(limit)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_by_mime_type(
        self, mime_type: str, skip: int = 0, limit: int = 100
    ) -> list[Media]:
        """Get media by MIME type"""
        query = (
            select(Media)
            .options(selectinload(Media.uploader))
            .where(Media.mime_type == mime_type)
            .order_by(Media.created_at.desc())
            .offset(skip)
            .limit(limit)
        )

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_by_uploader(
        self, uploader_id: str, skip: int = 0, limit: int = 100
    ) -> list[Media]:
        """Get media uploaded by user"""
        query = (
            select(Media)
            .where(Media.uploaded_by == uploader_id)
            .order_by(Media.created_at.desc())
            .offset(skip)
            .limit(limit)
        )

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def storage_path_exists(self, storage_path: str) -> bool:
        """Check if storage path exists"""
        result = await self.session.execute(
            select(Media.id).where(Media.storage_path == storage_path)
        )
        return result.scalar_one_or_none() is not None
