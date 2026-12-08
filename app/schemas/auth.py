import datetime
from typing import Optional, List

from pydantic import BaseModel, EmailStr, ConfigDict

from app.models.users import VerificationTypeEnum, InvitationStatusEnum


class Role(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class RoleNameOnly(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str


class RoleDetails(Role):
    created_at: datetime.datetime
    updated_at: datetime.datetime


class CreateRole(BaseModel):
    name: str


class UpdateRole(BaseModel):
    name: Optional[str] = None
    updated_at: datetime.datetime


class UserRole(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    role_id: int
    created_at: datetime.datetime
    updated_at: datetime.datetime


class AssignUserRole(BaseModel):
    user_id: int
    role_id: int


class VerificationToken(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    token: str
    type: VerificationTypeEnum
    expires_at: datetime.datetime
    created_at: datetime.datetime
    updated_at: datetime.datetime


class CreateVerificationToken(BaseModel):
    token: str
    type: VerificationTypeEnum
    expires_at: datetime.datetime


class UpdateVerificationToken(BaseModel):
    token: Optional[str] = None
    type: Optional[VerificationTypeEnum] = None
    expires_at: Optional[datetime.datetime] = None
    updated_at: datetime.datetime


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    sub: int
    exp: datetime.datetime | None = None
    roles: List[str]
    email: EmailStr
    name: str
    phone_number: str
    is_verified: bool
    has_active_subscription: bool


class PasswordResetToken(BaseModel):
    id: int
    user_id: int
    token: str
    expires_at: datetime.datetime
    created_at: datetime.datetime
    updated_at: datetime.datetime


class CreatePasswordResetToken(BaseModel):
    token: str
    expires_at: datetime.datetime


class UpdatePasswordResetToken(BaseModel):
    token: Optional[str] = None
    expires_at: Optional[datetime.datetime] = None
    updated_at: datetime.datetime


class InvitationLink(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nutritionist_id: int
    token: str
    status: InvitationStatusEnum
    expires_at: datetime.datetime
    created_at: datetime.datetime
    updated_at: datetime.datetime
    accepted_by: int | None = None
    accepted_at: datetime.datetime | None = None


class CreateInvitationLink(BaseModel):
    token: str
    expires_at: datetime.datetime


class UpdateInvitationLink(BaseModel):
    token: Optional[str] = None
    expires_at: Optional[datetime.datetime] = None
    updated_at: datetime.datetime


class UserLogin(BaseModel):
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    password: str


class UserData(BaseModel):
    sub: int
    exp: datetime.datetime
    roles: List[str]
    email: EmailStr
    name: str
    phone_number: str
    is_verified: bool


class UserVerificationOutput(BaseModel):
    is_verified: bool


class ResetPasswordIn(BaseModel):
    password: str
    token: str

class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str

class RequestPasswordReset(BaseModel):
    email: EmailStr
