import uuid
from enum import StrEnum

from sqlalchemy import String
from sqlmodel import Field, SQLModel

from app.models.mixins import TimestampMixin, uuid_pk


class PrivateFileKind(StrEnum):
    adoption_term = "adoption_term"


class PrivateFile(TimestampMixin, table=True):
    """Never public (spec §9): always in the private folder, served only by
    /api/admin/files/{id}. Deleted for real (no soft delete)."""

    __tablename__ = "private_files"

    id: uuid.UUID = uuid_pk()
    kind: PrivateFileKind = Field(sa_type=String(20))
    path: str = Field(max_length=64, unique=True)  # file name inside the private folder
    content_type: str = Field(max_length=40)
    size: int


class PrivateFileRead(SQLModel):
    id: uuid.UUID
    kind: PrivateFileKind
    content_type: str
    size: int
    url: str
