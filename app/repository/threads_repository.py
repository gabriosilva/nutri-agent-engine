import datetime

from sqlalchemy import select, delete, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError

import app.models.threads as threads_models
from app.core.config import logger


class ThreadsRepository:
    def __init__(self, db: AsyncSession):
        self.db: AsyncSession = db

    async def create(self, thread: threads_models.Thread) -> threads_models.Thread:
        try:
            self.db.add(thread)
            await self.db.commit()
            await self.db.refresh(thread)
            return thread
        except SQLAlchemyError as e:
            logger.error(f"Error creating thread: {e}")
            await self.db.rollback()
            raise

    async def get_by_thread_id(self, thread_id: str, row_lock=False) -> threads_models.Thread | None:
        try:
            stmt = select(threads_models.Thread).where(threads_models.Thread.thread_id == thread_id)
            if row_lock:
                stmt = stmt.with_for_update()
            result = await self.db.scalar(stmt)
            return result
        except SQLAlchemyError as e:
            logger.error(f"Error getting thread by thread_id {thread_id}: {e}")
            await self.db.rollback()
            raise

    async def get_by_user_id(self, user_id: int, row_lock=False) -> threads_models.Thread | None:
        try:
            stmt = select(threads_models.Thread).where(threads_models.Thread.user_id == user_id)
            if row_lock:
                stmt = stmt.with_for_update()
            result = await self.db.scalar(stmt)
            return result
        except SQLAlchemyError as e:
            logger.error(f"Error getting thread by user_id {user_id}: {e}")
            await self.db.rollback()
            raise

    async def delete_by_thread_id(self, thread_id: str) -> None:
        try:
            stmt = delete(threads_models.Thread).where(threads_models.Thread.thread_id == thread_id)
            await self.db.execute(stmt)
            await self.db.commit()
        except SQLAlchemyError as e:
            logger.error(f"Error deleting thread by thread_id {thread_id}: {e}")
            await self.db.rollback()
            raise

    async def delete_thread_by_id(self, id: int) -> None:
        try:
            stmt = delete(threads_models.Thread).where(threads_models.Thread.id == id)
            await self.db.execute(stmt)
            await self.db.commit()
        except SQLAlchemyError as e:
            logger.error(f"Error deleting thread by id {id}: {e}")
            await self.db.rollback()
            raise

    async def update_thread_status(self, thread_id: str, status: threads_models.ThreadStatusEnum) -> None:
        try:
            stmt = (
                update(threads_models.Thread)
                .where(threads_models.Thread.thread_id == thread_id)
                .values(status=status, updated_at=datetime.datetime.now())
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except SQLAlchemyError as e:
            logger.error(f"Error updating thread status for thread_id {thread_id}: {e}")
            await self.db.rollback()
            raise

    async def update_thread_status_by_id(self, id: int, status: threads_models.ThreadStatusEnum) -> None:
        try:
            stmt = (
                update(threads_models.Thread)
                .where(threads_models.Thread.id == id)
                .values(status=status, updated_at=datetime.datetime.now())
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except SQLAlchemyError as e:
            logger.error(f"Error updating thread status for id {id}: {e}")
            await self.db.rollback()
            # Don't re-raise here to prevent cascading failures when just updating status
            logger.warning(f"Failed to update thread status for id {id}, continuing...")

    async def update_thread_id_by_id(self, id: int, thread_id: str) -> None:
        try:
            stmt = (
                update(threads_models.Thread)
                .where(threads_models.Thread.id == id)
                .values(thread_id=thread_id, updated_at=datetime.datetime.now())
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except SQLAlchemyError as e:
            logger.error(f"Error updating thread_id for id {id}: {e}")
            await self.db.rollback()
            raise

    async def update(self, thread: threads_models.Thread) -> threads_models.Thread:
        try:
            await self.db.commit()
            await self.db.refresh(thread)
            return thread
        except SQLAlchemyError as e:
            logger.error(f"Error updating thread {thread.id}: {e}")
            await self.db.rollback()
            raise
