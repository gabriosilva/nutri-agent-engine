import datetime
from typing import Optional, List

from pydantic import BaseModel, ConfigDict, EmailStr

from app.schemas.auth import Role


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    first_name: str
    last_name: str
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    is_verified: bool
    is_active: bool
    gender: int
    birth_date: datetime.date
    roles: List[Role]


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    first_name: str
    last_name: str
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    is_verified: bool
    is_active: bool

class UserInDB(User):
    password: str


class UserDetails(User):
    stripe_customer_id: str
    document_number: Optional[str] = None
    email_verified: bool
    phone_number_verified: bool
    created_at: datetime.datetime
    updated_at: datetime.datetime
    has_active_subscription: Optional[bool] = None


class CreateUser(BaseModel):
    first_name: str
    last_name: str
    email: Optional[EmailStr] = None
    phone_number: str
    document_number: Optional[str] = None
    gender: int
    birth_date: datetime.date
    password: str


class CreateNutritionist(CreateUser):
    document_number: str
    email: EmailStr


class UpdateUser(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    # TODO: add enum validation for gender field to prevent invalid values
    gender: Optional[int] = None
    birth_date: Optional[datetime.date] = None

class SessionTokenOutput(BaseModel):
    token: str
    expires_at: datetime.datetime
    user: UserSummary
    roles: List[Role]
    has_active_subscription: bool
