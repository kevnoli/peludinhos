import uuid

from sqlmodel import Field

from app.models.mixins import TimestampMixin, uuid_pk


class PendingPurge(TimestampMixin, table=True):
    __tablename__ = "pending_purges"

    id: uuid.UUID = uuid_pk()
    prefix: str = Field(max_length=100)
