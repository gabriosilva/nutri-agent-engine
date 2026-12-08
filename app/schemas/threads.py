from pydantic import BaseModel, ConfigDict

from app.models.threads import ThreadStatusEnum


class Thread(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    thread_id: str
    user_id: int
    status: ThreadStatusEnum
    created_at: str
    updated_at: str


class CreateThreadSchema(BaseModel):
    thread_id: str
    user_id: int
    status: ThreadStatusEnum
