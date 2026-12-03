import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import String
from sqlmodel import Field, SQLModel

from app.models.animal import AnimalStatus
from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk
from app.models.photo import PhotoRead


class TimelineType(StrEnum):
    rescue = "rescue"
    vet = "vet"
    medication = "medication"
    foster_change = "foster_change"
    adoption = "adoption"
    update = "update"
    missing = "missing"
    found = "found"
    death = "death"


class TimelineBase(SQLModel):
    type: TimelineType = Field(sa_type=String(20))
    text: str = Field(default="", max_length=4000)
    is_public: bool = True


class TimelineEntry(TimelineBase, TimestampMixin, SoftDeleteMixin, table=True):
    __tablename__ = "timeline"

    id: uuid.UUID = uuid_pk()
    animal_id: uuid.UUID = Field(foreign_key="animals.id", index=True)
    occurred_at: datetime = ts_field(nullable=False)
    photo_id: uuid.UUID | None = Field(default=None, foreign_key="photos.id", ondelete="SET NULL")
    new_status: AnimalStatus | None = Field(default=None, sa_type=String(20))
    # Written by a flow: the adoption or stay it belongs to (internal, never read out).
    adoption_id: uuid.UUID | None = Field(
        default=None, foreign_key="adoptions.id", ondelete="SET NULL", index=True
    )
    foster_stay_id: uuid.UUID | None = Field(
        default=None, foreign_key="foster_stays.id", ondelete="SET NULL", index=True
    )


class TimelineCreate(TimelineBase):
    animal_id: uuid.UUID
    occurred_at: date
    new_status: AnimalStatus | None = None
    photo_id: uuid.UUID | None = None


class TimelineUpdate(SQLModel):
    """new_status can't be edited: a status change is the action itself."""

    type: TimelineType | None = None
    text: str | None = Field(default=None, max_length=4000)
    is_public: bool | None = None
    occurred_at: date | None = None
    photo_id: uuid.UUID | None = None


class TimelineRead(TimelineBase):
    id: uuid.UUID
    animal_id: uuid.UUID
    occurred_at: datetime
    new_status: AnimalStatus | None
    photo: PhotoRead | None = None
    created_at: datetime
