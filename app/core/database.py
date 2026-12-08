import contextlib
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy.ext.declarative import declarative_base

from app.core.config import settings

Base = declarative_base()


class DatabaseSessionManager:
    def __init__(self, host: str, engine_kwargs: dict[str, any] = {}):
        self._engine = create_async_engine(host, **engine_kwargs)
        self.__sessionmaker = async_sessionmaker(
            bind=self._engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            class_=AsyncSession
        )

    async def close(self):
        await self._engine.dispose()

    @contextlib.asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.__sessionmaker() as session:
            yield session


session_manager = DatabaseSessionManager(settings.DATABASE_URL,
                                         {
                                             "echo": False, "pool_size": 15, "max_overflow": 5, "pool_timeout": 30,
                                             "pool_recycle": 1800, "pool_pre_ping": True,
                                         })


async def get_db_session() -> AsyncIterator[AsyncSession]:
    async with session_manager.session() as session:
        yield session
