import uuid
from datetime import date, datetime
from enum import StrEnum

from pydantic import field_validator
from sqlalchemy import String
from sqlmodel import Field, SQLModel

from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk
from app.models.photo import PhotoAdminRead, PhotoRead
from app.timeutil import local_day, utcnow

MAX_AMOUNT_CENTS = 2_147_483_647


class ExpenseCategory(StrEnum):
    vet = "vet"
    medication = "medication"
    food = "food"
    transport = "transport"
    foster = "foster"
    other = "other"


class ExpenseBase(SQLModel):
    category: ExpenseCategory = Field(sa_type=String(20))
    amount_cents: int = Field(ge=1, le=MAX_AMOUNT_CENTS)
    description: str = Field(default="", max_length=500)  # public, shown as typed (spec §2)


class Expense(ExpenseBase, TimestampMixin, SoftDeleteMixin, table=True):
    """Spending only: the app has no income records (spec §4). Expenses are
    accounting history: they never follow their animal or vaquinha when
    those are deleted, the link just stops showing (spec §8)."""

    __tablename__ = "expenses"

    id: uuid.UUID = uuid_pk()
    spent_at: datetime = ts_field(nullable=False, index=True)
    receipt_photo_id: uuid.UUID | None = Field(
        default=None, foreign_key="photos.id", ondelete="SET NULL", unique=True
    )
    # Receipts are private by default: a Pix receipt shows names and part of a CPF.
    receipt_public: bool = False
    animal_id: uuid.UUID | None = Field(
        default=None, foreign_key="animals.id", ondelete="SET NULL", index=True
    )
    fundraiser_id: uuid.UUID | None = Field(
        default=None, foreign_key="fundraisers.id", ondelete="SET NULL", index=True
    )


class ExpenseCreate(ExpenseBase):
    spent_at: date = Field(default_factory=lambda: local_day(utcnow()))
    animal_id: uuid.UUID | None = None
    fundraiser_id: uuid.UUID | None = None
    receipt_photo_id: uuid.UUID | None = None
    receipt_public: bool = False


class ExpenseUpdate(SQLModel):
    category: ExpenseCategory | None = None
    amount_cents: int | None = Field(default=None, ge=1, le=MAX_AMOUNT_CENTS)
    description: str | None = Field(default=None, max_length=500)
    spent_at: date | None = None
    animal_id: uuid.UUID | None = None
    fundraiser_id: uuid.UUID | None = None
    receipt_photo_id: uuid.UUID | None = None
    receipt_public: bool | None = None

    @field_validator("category", "amount_cents", "description", "spent_at", "receipt_public")
    @classmethod
    def _reject_null(cls, value):
        if value is None:
            raise ValueError("O campo não pode ser nulo.")
        return value


class ExpenseAnimal(SQLModel):
    id: uuid.UUID
    slug: str
    name: str


class ExpenseDetails(ExpenseBase):
    id: uuid.UUID
    spent_at: datetime
    animal_id: uuid.UUID | None
    animal: ExpenseAnimal | None = None
    fundraiser_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class ExpenseRead(ExpenseDetails):
    """Public. Deleted links and private receipts are hidden."""

    receipt: PhotoRead | None = None


class ExpenseAdminRead(ExpenseDetails):
    receipt: PhotoAdminRead | None = None
    receipt_public: bool


class CategoryTotal(SQLModel):
    category: ExpenseCategory
    total_cents: int


class AnimalExpenses(SQLModel):
    total_cents: int
    expenses: list[ExpenseRead]


class MonthAnimal(SQLModel):
    id: uuid.UUID
    slug: str
    name: str


class MonthlyReport(SQLModel):
    """The same report for the public and the admin: spending only (spec §4)."""

    month: str  # YYYY-MM, America/Bahia
    total_cents: int
    by_category: list[CategoryTotal]
    expenses: list[ExpenseRead]
    rescues: list[MonthAnimal]
    adoptions: list[MonthAnimal]
