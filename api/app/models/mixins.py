import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

from app.timeutil import utcnow


def ts_field(**kwargs):
    """A timestamptz column (SQLModel maps datetime to naive DateTime by default)."""
    return Field(sa_type=DateTime(timezone=True), **kwargs)


def uuid_pk():
    return Field(default_factory=uuid.uuid4, primary_key=True)


class TimestampMixin(SQLModel):
    """On every table. `*_by` are filled by the before_flush hook in app.db
    from the request's user (null for system jobs)."""

    created_at: datetime = ts_field(default_factory=utcnow, nullable=False)
    updated_at: datetime = ts_field(default_factory=utcnow, nullable=False)
    created_by: uuid.UUID | None = Field(default=None, foreign_key="users.id", ondelete="SET NULL")
    updated_by: uuid.UUID | None = Field(default=None, foreign_key="users.id", ondelete="SET NULL")


class SoftDeleteMixin(SQLModel):
    """On content tables. Rows with deleted_at set are hidden by the default
    filter in app.db unless a query opts out with include_deleted."""

    deleted_at: datetime | None = ts_field(default=None, index=True)
    deleted_by: uuid.UUID | None = Field(default=None, foreign_key="users.id", ondelete="SET NULL")
