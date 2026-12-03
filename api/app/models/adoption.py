import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Index, String, text
from sqlmodel import Field, SQLModel

from app.models.animal import AnimalRef
from app.models.foster_stay import FosterStayRead
from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk
from app.models.person import PersonRead, PersonRef


class AdoptionStatus(StrEnum):
    active = "active"
    returned = "returned"


class AdoptionBase(SQLModel):
    term_signed: bool = False
    notes: str = Field(default="", max_length=4000)


class Adoption(AdoptionBase, TimestampMixin, SoftDeleteMixin, table=True):
    __tablename__ = "adoptions"
    __table_args__ = (
        Index(
            "uq_adoptions_one_active",
            "animal_id",
            unique=True,
            postgresql_where=text("status = 'active' AND deleted_at IS NULL"),
        ),
    )

    id: uuid.UUID = uuid_pk()
    animal_id: uuid.UUID = Field(foreign_key="animals.id", index=True)
    person_id: uuid.UUID = Field(foreign_key="people.id", index=True)
    adopted_at: datetime = ts_field(nullable=False)
    status: AdoptionStatus = Field(default=AdoptionStatus.active, sa_type=String(10))
    returned_at: datetime | None = ts_field(default=None)
    return_reason: str | None = Field(default=None, max_length=4000)
    term_file_id: uuid.UUID | None = Field(default=None, foreign_key="private_files.id", ondelete="SET NULL")


class AdoptionCreate(AdoptionBase):
    """Registrar adoção. The person is created first if new (spec §5), so a
    retry never duplicates them."""

    person_id: uuid.UUID
    adopted_at: date
    term_file_id: uuid.UUID | None = None
    # The adopter agreed to have their data kept for follow-up (spec §7).
    consent: bool


class AdoptionUpdate(SQLModel):
    term_signed: bool | None = None
    term_file_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=4000)
    return_reason: str | None = Field(default=None, max_length=4000)


class AdoptionReturn(SQLModel):
    """Registrar devolução: the animal goes to a foster home (spec §5)."""

    returned_at: date
    return_reason: str = Field(default="", max_length=4000)
    foster_person_id: uuid.UUID


class AdoptionRead(AdoptionBase):
    id: uuid.UUID
    animal: AnimalRef
    person: PersonRef
    adopted_at: datetime
    status: AdoptionStatus
    returned_at: datetime | None
    return_reason: str | None
    term_file_id: uuid.UUID | None
    created_at: datetime


class PersonDetail(PersonRead):
    """Person page: contact details, then adoptions and stays (current first)."""

    adoptions: list[AdoptionRead] = []
    foster_stays: list[FosterStayRead] = []
    # Deleted adoptions or stays count: such a person can only be anonymized.
    has_history: bool = False
