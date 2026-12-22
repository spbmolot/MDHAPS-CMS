import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from app.db.base import Base

async def main():
    engine = create_async_engine('sqlite+aiosqlite:///./content/mdhaps.db')
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print('tables created')

if __name__ == '__main__':
    asyncio.run(main())
