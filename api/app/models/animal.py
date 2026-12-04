import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, model_validator
from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk
from app.models.person import PersonRef
from app.models.photo import PhotoRead


class Species(StrEnum):
    dog = "dog"
    cat = "cat"


class Sex(StrEnum):
    male = "male"
    female = "female"


class Size(StrEnum):
    small = "small"
    medium = "medium"
    large = "large"


class FivFelv(StrEnum):
    not_tested = "not_tested"
    negative = "negative"
    positive = "positive"


class AnimalStatus(StrEnum):
    rescued = "rescued"
    in_treatment = "in_treatment"
    in_foster = "in_foster"
    available = "available"
    missing = "missing"
    adopted = "adopted"
    deceased = "deceased"


# Set only by their own flows (spec §5): adoption and foster stays.
FLOW_STATUSES = {AnimalStatus.adopted, AnimalStatus.in_foster}


MAX_TRAITS = 15
MAX_TRAIT_LENGTH = 40


def clean_traits(traits: list[str]) -> list[str]:
    """Free text (Dócil, Castrada, Medrosa…): trimmed, first letter upper case,
    blanks and repeats (ignoring case) dropped, order kept."""
    out: list[str] = []
    seen: set[str] = set()
    for raw in traits:
        t = " ".join(raw.split())
        if not t or t.casefold() in seen:
            continue
        if len(t) > MAX_TRAIT_LENGTH:
            raise ValueError(f"Cada característica pode ter até {MAX_TRAIT_LENGTH} letras: “{t}”.")
        seen.add(t.casefold())
        out.append(t[0].upper() + t[1:])
    if len(out) > MAX_TRAITS:
        raise ValueError(f"Até {MAX_TRAITS} características.")
    return out


Traits = Annotated[list[str], AfterValidator(clean_traits)]


class AnimalBase(SQLModel):
    name: str = Field(min_length=1, max_length=60)
    species: Species = Field(default=Species.dog, sa_type=String(10))
    sex: Sex = Field(sa_type=String(10))
    age_estimate: str = Field(default="", max_length=40)
    size: Size | None = Field(default=None, sa_type=String(10))  # dogs only
    fiv_felv: FivFelv | None = Field(default=None, sa_type=String(12))  # cats only
    found_location: str = Field(default="", max_length=200)
    current_location: str = Field(default="", max_length=200)  # public, coarse
    description: str = Field(default="", max_length=5000)


def check_species_fields(species: Species | None, size, fiv_felv) -> None:
    if species == Species.cat and size is not None:
        raise ValueError("Porte é só para cães.")
    if species == Species.dog and fiv_felv is not None:
        raise ValueError("FIV/FeLV é só para gatos.")


class Animal(AnimalBase, TimestampMixin, SoftDeleteMixin, table=True):
    __tablename__ = "animals"

    id: uuid.UUID = uuid_pk()
    # Reserved forever, even after delete: a plain unique index plus tombstones (spec §8).
    slug: str = Field(max_length=80, unique=True)
    traits: list = Field(default_factory=list, sa_type=JSONB)  # list of short texts
    status: AnimalStatus = Field(default=AnimalStatus.rescued, sa_type=String(20), index=True)
    rescued_at: datetime = ts_field(nullable=False)
    private_notes: str = Field(default="", max_length=5000)
    purged_at: datetime | None = ts_field(default=None)


class AnimalCreate(AnimalBase):
    traits: Traits = Field(default_factory=list)
    rescued_at: date
    # Adopted and Em LT come from their own flows, never from here.
    status: AnimalStatus = AnimalStatus.rescued
    private_notes: str = Field(default="", max_length=5000)

    @model_validator(mode="after")
    def _check(self) -> Self:
        check_species_fields(self.species, self.size, self.fiv_felv)
        if self.status in FLOW_STATUSES:
            raise ValueError("Adotado e Em LT são definidos pelos fluxos de adoção e de LT.")
        return self


class AnimalUpdate(SQLModel):
    """Status isn't here: it changes through timeline entries and flows."""

    name: str | None = Field(default=None, min_length=1, max_length=60)
    species: Species | None = None
    sex: Sex | None = None
    age_estimate: str | None = Field(default=None, max_length=40)
    size: Size | None = None
    traits: Traits | None = None
    fiv_felv: FivFelv | None = None
    found_location: str | None = Field(default=None, max_length=200)
    current_location: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    rescued_at: date | None = None
    private_notes: str | None = Field(default=None, max_length=5000)


class OpenRequest(BaseModel):
    type: str
    title: str


class LastEntry(BaseModel):
    type: str
    occurred_at: datetime


class StatusChange(SQLModel):
    """Body of deleting or restoring an adoption or stay the status depends on."""

    status: AnimalStatus | None = None


class AnimalRef(SQLModel):
    id: uuid.UUID
    slug: str
    name: str
    status: AnimalStatus


class AnimalRead(AnimalBase):
    id: uuid.UUID
    slug: str
    traits: list[str]
    status: AnimalStatus
    rescued_at: datetime
    created_at: datetime
    updated_at: datetime
    photos: list[PhotoRead] = []
    cover: PhotoRead | None = None


class AnimalListItem(AnimalRead):
    """The list the admin asked for (spec §9): everything to show who needs help,
    where each one is and what it's doing. Summaries use public rows only."""

    open_requests: list[OpenRequest] = []
    last_entry: LastEntry | None = None


class RelationBrief(BaseModel):
    """The "Adotante" or "LT atual" card on the admin animal page."""

    id: uuid.UUID  # adoption or foster stay id
    person: PersonRef
    since: datetime


class AnimalAdminRead(AnimalListItem):
    private_notes: str
    active_adoption: RelationBrief | None = None
    current_stay: RelationBrief | None = None
