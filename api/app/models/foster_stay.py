import uuid
from datetime import date, datetime

from sqlalchemy import Index, text
from sqlmodel import Field, SQLModel

from app.models.animal import AnimalRef, AnimalStatus
from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk
from app.models.person import PersonRef


class FosterStart(SQLModel):
    person_id: uuid.UUID
    started_at: date


class FosterStay(TimestampMixin, SoftDeleteMixin, table=True):
    __tablename__ = "foster_stays"
    __table_args__ = (
        Index(
            "uq_foster_stays_one_open",
            "animal_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL AND deleted_at IS NULL"),
        ),
    )

    id: uuid.UUID = uuid_pk()
    animal_id: uuid.UUID = Field(foreign_key="animals.id", index=True)
    person_id: uuid.UUID = Field(foreign_key="people.id", index=True)
    started_at: datetime = ts_field(nullable=False)
    ended_at: datetime | None = ts_field(default=None)


class FosterEnd(SQLModel):
    """Ending a stay asks for the next status (spec §5)."""

    ended_at: date
    next_status: AnimalStatus


class FosterStayRead(SQLModel):
    id: uuid.UUID
    animal: AnimalRef
    person: PersonRef
    started_at: datetime
    ended_at: datetime | None
    created_at: datetime
