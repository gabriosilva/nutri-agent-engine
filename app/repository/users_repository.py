from typing import Type

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from sqlmodel import select, or_

import app.models.users as user_models
from app.models import User


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db: AsyncSession = db

    async def get(self, user_id: int) -> Type[User] | None:
        return await self.db.get(user_models.User, user_id)

    async def create(self, user: user_models.User) -> user_models.User:
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def update(self, user: user_models.User) -> user_models.User:
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def deactivate(self, user: user_models.User) -> user_models.User:
        user.is_active = False
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def get_by_email(
        self, email: str, with_roles: bool = False
    ) -> user_models.User | None:
        stmt = select(user_models.User).where(
            func.lower(user_models.User.email) == email.lower()
        )
        if with_roles:
            stmt = stmt.options(joinedload(user_models.User.roles))
        return await self.db.scalar(stmt)

    async def get_by_phone_number(
        self,
        phone_number: str,
        with_roles: bool = False,
        load_subscriptions: bool = False,
    ) -> user_models.User | None:
        stmt = select(user_models.User).where(
            user_models.User.phone_number == phone_number
        )
        if with_roles:
            stmt = stmt.options(joinedload(user_models.User.roles))
        if load_subscriptions:
            stmt = stmt.options(joinedload(user_models.User.subscriptions))
        return await self.db.scalar(stmt)

    async def get_by_document_number(
        self, document_number: str, with_roles: bool = False
    ) -> user_models.User | None:
        stmt = select(user_models.User).where(
            user_models.User.document_number == document_number
        )
        if with_roles:
            stmt = stmt.options(joinedload(user_models.User.roles))
        return await self.db.scalar(stmt)

    async def get_by_email_or_phone_number(
        self, email: str, phone_number: str
    ) -> user_models.User | None:
        stmt = select(user_models.User).where(
            or_(
                func.lower(user_models.User.email) == email.lower(),
                user_models.User.phone_number == phone_number,
            )
        )
        return await self.db.scalar(stmt)

    async def get_by_email_phone_or_document_number(
        self,
        email: str,
        phone_number: str,
        document_number: str,
        with_roles: bool = False,
    ) -> user_models.User | None:
        stmt = select(user_models.User).where(
            or_(
                func.lower(user_models.User.email) == email.lower(),
                user_models.User.phone_number == phone_number,
                user_models.User.document_number == document_number,
            )
        )
        if with_roles:
            stmt = stmt.options(joinedload(user_models.User.roles))
        return await self.db.scalar(stmt)
