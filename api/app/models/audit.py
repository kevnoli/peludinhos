import uuid

from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from app.models.mixins import TimestampMixin, uuid_pk


class AuditLog(TimestampMixin, table=True):
    """Append-only. `diff` holds changed field names only, never values (spec §7);
    the time of the action is created_at."""

    __tablename__ = "audit_log"

    id: uuid.UUID = uuid_pk()
    user_id: uuid.UUID | None = Field(default=None, foreign_key="users.id", ondelete="SET NULL", index=True)
    action: str = Field(max_length=30)  # create | update | delete | restore | or a custom verb
    entity: str = Field(max_length=40)
    entity_id: str = Field(max_length=64, index=True)
    diff: dict = Field(default_factory=dict, sa_type=JSONB)
