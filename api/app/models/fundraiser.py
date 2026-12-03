import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import String
from sqlmodel import Field, SQLModel

from app.models.expense import ExpenseRead
from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk


class FundraiserType(StrEnum):
    vaquinha = "vaquinha"
    transport = "transport"
    foster = "foster"
    food = "food"
    medication = "medication"


class FundraiserStatus(StrEnum):
    open = "open"
    closed = "closed"


class FundraiserBase(SQLModel):
    type: FundraiserType = Field(sa_type=String(20))
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=4000)
    goal_cents: int | None = Field(default=None, ge=1)  # null = no money goal


class Fundraiser(FundraiserBase, TimestampMixin, SoftDeleteMixin, table=True):
    __tablename__ = "fundraisers"

    id: uuid.UUID = uuid_pk()
    animal_id: uuid.UUID | None = Field(default=None, foreign_key="animals.id", index=True)
    # Updated by hand from the admin's spreadsheet; never sent to the public (spec §4).
    raised_cents: int | None = Field(default=None, ge=0)
    raised_updated_at: datetime | None = ts_field(default=None)
    status: FundraiserStatus = Field(default=FundraiserStatus.open, sa_type=String(10), index=True)
    closed_at: datetime | None = ts_field(default=None)

    @property
    def missing_cents(self) -> int | None:
        if self.goal_cents is None:
            return None
        return max(self.goal_cents - (self.raised_cents or 0), 0)


class FundraiserCreate(FundraiserBase):
    animal_id: uuid.UUID | None = None


class FundraiserUpdate(SQLModel):
    type: FundraiserType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    goal_cents: int | None = Field(default=None, ge=1)
    animal_id: uuid.UUID | None = None
    # "Atualizar valor": also stamps raised_updated_at.
    raised_cents: int | None = Field(default=None, ge=0)


class FundraiserAnimal(SQLModel):
    id: uuid.UUID
    slug: str
    name: str


class FundraiserRead(FundraiserBase):
    """Public: `missing_cents` instead of the amount raised."""

    id: uuid.UUID
    animal: FundraiserAnimal | None = None
    status: FundraiserStatus
    missing_cents: int | None
    raised_updated_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    # Concluded vaquinhas list what was done with the help (spec §4).
    expenses: list[ExpenseRead] = Field(default_factory=list)


class FundraiserAdminRead(FundraiserRead):
    raised_cents: int | None
