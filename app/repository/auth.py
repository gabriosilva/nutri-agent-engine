import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

import app.models.auth as auth_models


class AuthRepository:
    def __init__(self, db: AsyncSession):
        self.db: AsyncSession = db

    async def get_role_by_name(self, role_name: str) -> auth_models.Role | None:
        stmt = select(auth_models.Role).where(auth_models.Role.name == role_name)
        return await self.db.scalar(stmt)

    async def get_role_by_id(self, role_id: int) -> auth_models.Role | None:
        stmt = select(auth_models.Role).where(auth_models.Role.id == role_id)
        return await self.db.scalar(stmt)

    async def get_verification_token(self, token: str) -> auth_models.VerificationToken | None:
        stmt = select(auth_models.VerificationToken).where(auth_models.VerificationToken.token == token)
        return await self.db.scalar(stmt)

    async def get_verification_tokens_by_user_id_and_type(self, user_id: int,
                                                          token_type: auth_models.VerificationTypeEnum) -> [
        auth_models.VerificationToken]:
        stmt = select(auth_models.VerificationToken).where(auth_models.VerificationToken.user_id == user_id,
                                                           auth_models.VerificationToken.type == token_type)
        return (await self.db.scalars(stmt)).all()

    async def add_verification_token(self, token: auth_models.VerificationToken):
        self.db.add(token)
        await self.db.commit()
        await self.db.refresh(token)
        return token

    async def remove_verification_token(self, token: auth_models.VerificationToken):
        await self.db.delete(token)
        await self.db.commit()
        return token

    async def add_password_reset_token(self, token: auth_models.PasswordResetToken):
        self.db.add(token)
        await self.db.commit()
        await self.db.refresh(token)
        return token

    async def get_password_reset_token(self, token: str) -> auth_models.PasswordResetToken | None:
        stmt = select(auth_models.PasswordResetToken).where(auth_models.PasswordResetToken.token == token)
        return await self.db.scalar(stmt)

    async def remove_password_reset_token(self, token: auth_models.PasswordResetToken):
        await self.db.delete(token)
        await self.db.commit()
        return token

    async def get_password_reset_token_by_user_id(self, user_id: int) -> auth_models.PasswordResetToken | None:
        stmt = select(auth_models.PasswordResetToken).where(auth_models.PasswordResetToken.user_id == user_id)
        return await self.db.scalar(stmt)

    async def get_password_reset_tokens_by_user_id(self, user_id: int) -> [auth_models.PasswordResetToken]:
        stmt = select(auth_models.PasswordResetToken).where(auth_models.PasswordResetToken.user_id == user_id)
        return (await self.db.scalars(stmt)).all()

    async def get_active_verification_token_by_user_id_and_type(
            self, user_id: int, token_type: auth_models.VerificationTypeEnum
    ) -> auth_models.VerificationToken | None:
        stmt = select(auth_models.VerificationToken).where(
            auth_models.VerificationToken.user_id == user_id,
            auth_models.VerificationToken.type == token_type,
            auth_models.VerificationToken.expires_at > datetime.datetime.utcnow()
        ).order_by(auth_models.VerificationToken.created_at.desc())
        return await self.db.scalar(stmt)
