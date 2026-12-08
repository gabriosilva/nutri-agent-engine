import datetime
from enum import Enum

from sqlalchemy import ForeignKey
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ThreadStatusEnum(Enum):
    READY = "ready"
    BUSY = "busy"
    ERROR = "error"


class Thread(Base):
    __tablename__ = "threads"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    thread_id: Mapped[str] = mapped_column(nullable=False, unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[ThreadStatusEnum] = mapped_column(SqlEnum(ThreadStatusEnum, name="thread_status"), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(default=datetime.datetime.now, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(default=datetime.datetime.now, nullable=False)
