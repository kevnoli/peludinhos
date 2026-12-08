import uuid
from datetime import date, datetime
from enum import StrEnum

from pydantic import field_validator, model_validator
from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.expense import ExpenseRead
from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk
from app.models.person import normalize_whatsapp
from app.timeutil import day_at_noon


class FundraiserType(StrEnum):
    vaquinha = "vaquinha"
    transport = "transport"
    foster = "foster"
    food = "food"
    medication = "medication"


class FundraiserStatus(StrEnum):
    open = "open"
    closed = "closed"


def _whatsapp(v):
    """Digits with the country code; empty becomes null."""
    if not isinstance(v, str):
        return v
    return normalize_whatsapp(v) or None


def _name(v):
    """Null clears the name, like an empty string (the column is not nullable)."""
    return (v or "").strip() if v is None or isinstance(v, str) else v


# Raffles ("rifas") only go with requests for money (spec §4).
RAFFLE_TYPES = {FundraiserType.vaquinha, FundraiserType.medication, FundraiserType.food}
MAX_RAFFLE_NUMBERS = 1000


class RafflePrize(SQLModel):
    name: str = Field(min_length=1, max_length=120)
    # Set by the admin after the draw; must be a sold number.
    winning_number: int | None = Field(default=None, ge=1, le=MAX_RAFFLE_NUMBERS)

    @field_validator("name", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class RaffleBase(SQLModel):
    number_count: int = Field(ge=2, le=MAX_RAFFLE_NUMBERS)  # numbers 1..number_count
    price_cents: int = Field(ge=1, le=2_147_483_647)  # per number
    prizes: list[RafflePrize] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def _check_winners(self):
        seen: set[int] = set()
        for p in self.prizes:
            n = p.winning_number
            if n is None:
                continue
            if n > self.number_count:
                raise ValueError(f"O número {n} não existe nesta rifa.")
            if n in seen:
                raise ValueError(f"O número {n} já ganhou outro prêmio.")
            seen.add(n)
        return self


class RaffleInput(RaffleBase):
    """Create or edit a raffle. The sold numbers have their own endpoint."""

    draw_on: date | None = None  # "Sorteio em", optional

    def stored(self, sales: "RaffleAdmin | None") -> dict:
        """The JSON kept in `fundraisers.raffle`, keeping the sales so far."""
        data = RaffleAdmin(
            **self.model_dump(exclude={"draw_on"}),
            draw_at=day_at_noon(self.draw_on) if self.draw_on else None,
            sold_numbers=sales.sold_numbers if sales else [],
            buyers=sales.buyers if sales else [],
            sales_closed_at=sales.sales_closed_at if sales else None,
        )
        return data.model_dump(mode="json")


class Raffle(RaffleBase):
    """Public, like the crossed-out numbers on the flyers they share."""

    draw_at: datetime | None = None
    sold_numbers: list[int] = Field(default_factory=list)
    # "Vendas encerradas": the public can't pick numbers, and the draw can start.
    sales_closed_at: datetime | None = None

    @property
    def drawn(self) -> bool:
        return any(p.winning_number is not None for p in self.prizes)


class RaffleBuyer(SQLModel):
    """Who bought which numbers. Admin only: never sent to the public."""

    name: str = Field(min_length=1, max_length=80)
    whatsapp: str | None = Field(default=None, max_length=20)  # digits with country code
    numbers: list[int] = Field(min_length=1, max_length=MAX_RAFFLE_NUMBERS)

    _normalize_whatsapp = field_validator("whatsapp", mode="before")(_whatsapp)

    @field_validator("name", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class RaffleAdmin(Raffle):
    # Each sold number belongs to at most one buyer; sold numbers without a
    # buyer are fine (marked before names were kept, or not known yet).
    buyers: list[RaffleBuyer] = Field(default_factory=list)


class RaffleWinner(SQLModel):
    """The number drawn for one prize; null undoes it."""

    number: int | None = Field(default=None, ge=1, le=MAX_RAFFLE_NUMBERS)


class RaffleSales(SQLModel):
    """Replaces the sales: the buyers with their numbers, and the numbers sold
    without a name."""

    buyers: list[RaffleBuyer] = Field(default_factory=list, max_length=MAX_RAFFLE_NUMBERS)
    numbers: list[int] = Field(default_factory=list, max_length=MAX_RAFFLE_NUMBERS)


class FundraiserBase(SQLModel):
    type: FundraiserType = Field(sa_type=String(20))
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=4000)
    goal_cents: int | None = Field(default=None, ge=1)  # null = no money goal
    # Who answers for a request that isn't money (carona, LT…). Public, like the
    # adoption contact; empty means the adoption contact from the settings.
    contact_name: str = Field(default="", max_length=80)
    contact_whatsapp: str | None = Field(default=None, max_length=20)  # digits with country code


class Fundraiser(FundraiserBase, TimestampMixin, SoftDeleteMixin, table=True):
    __tablename__ = "fundraisers"

    id: uuid.UUID = uuid_pk()
    animal_id: uuid.UUID | None = Field(default=None, foreign_key="animals.id", index=True)
    # Updated by hand from the admin's spreadsheet; never sent to the public (spec §4).
    raised_cents: int | None = Field(default=None, ge=0)
    raised_updated_at: datetime | None = ts_field(default=None)
    status: FundraiserStatus = Field(default=FundraiserStatus.open, sa_type=String(10), index=True)
    closed_at: datetime | None = ts_field(default=None)
    # A `Raffle` as JSON, or null. Lives on the request so it's deleted,
    # restored and purged with it.
    raffle: dict | None = Field(default=None, sa_type=JSONB)

    @property
    def missing_cents(self) -> int | None:
        if self.goal_cents is None:
            return None
        return max(self.goal_cents - (self.raised_cents or 0), 0)


class FundraiserCreate(FundraiserBase):
    animal_id: uuid.UUID | None = None
    raffle: RaffleInput | None = None

    _normalize_whatsapp = field_validator("contact_whatsapp", mode="before")(_whatsapp)
    _strip_name = field_validator("contact_name", mode="before")(_name)


class FundraiserUpdate(SQLModel):
    type: FundraiserType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    goal_cents: int | None = Field(default=None, ge=1)
    animal_id: uuid.UUID | None = None
    # "Atualizar valor": also stamps raised_updated_at.
    raised_cents: int | None = Field(default=None, ge=0)
    contact_name: str | None = Field(default=None, max_length=80)
    contact_whatsapp: str | None = Field(default=None, max_length=20)  # null or "" = the adoption contact
    raffle: RaffleInput | None = None  # null removes the raffle

    _normalize_whatsapp = field_validator("contact_whatsapp", mode="before")(_whatsapp)
    _strip_name = field_validator("contact_name", mode="before")(_name)


class FundraiserAnimal(SQLModel):
    id: uuid.UUID
    slug: str
    name: str


class FundraiserReadBase(FundraiserBase):
    id: uuid.UUID
    animal: FundraiserAnimal | None = None
    status: FundraiserStatus
    missing_cents: int | None
    raised_updated_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    # Concluded vaquinhas list what was done with the help (spec §4).
    expenses: list[ExpenseRead] = Field(default_factory=list)


class FundraiserRead(FundraiserReadBase):
    """Public: `missing_cents` instead of the amount raised, and the raffle
    without its buyers."""

    raffle: Raffle | None = None


class FundraiserAdminRead(FundraiserReadBase):
    raised_cents: int | None
    raffle: RaffleAdmin | None = None
