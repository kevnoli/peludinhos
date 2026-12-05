import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import field_validator
from sqlalchemy import String
from sqlmodel import Field, SQLModel

from app.models.mixins import SoftDeleteMixin, TimestampMixin, ts_field, uuid_pk
from app.models.person import normalize_whatsapp
from app.models.photo import PhotoRead

MAX_BAZAAR_PHOTOS = 5


class BazaarStatus(StrEnum):
    available = "available"
    reserved = "reserved"
    sold = "sold"


class BazaarItemBase(SQLModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=4000)
    details: str = Field(default="", max_length=300)  # size, condition… (free text)
    price_cents: int | None = Field(default=None, ge=1, le=2_147_483_647)  # null = a combinar
    # This item's contact, digits with country code. Null: the bazar's default
    # (settings.bazar_whatsapp, else the adoption contact).
    whatsapp: str | None = Field(default=None, max_length=20)


class BazaarItem(BazaarItemBase, TimestampMixin, SoftDeleteMixin, table=True):
    """A showcase item (spec §6): no buyer data, no money recorded."""

    __tablename__ = "bazaar_items"

    id: uuid.UUID = uuid_pk()
    # Reserved forever, like animal slugs: a purged item stays as a tombstone (spec §8).
    slug: str = Field(max_length=100, unique=True)
    status: BazaarStatus = Field(default=BazaarStatus.available, sa_type=String(10), index=True)
    sold_at: datetime | None = ts_field(default=None)
    purged_at: datetime | None = ts_field(default=None)


def _whatsapp(v):
    """Empty means the bazar's default number."""
    if not isinstance(v, str):
        return v
    return normalize_whatsapp(v) or None


class BazaarItemCreate(BazaarItemBase):
    status: BazaarStatus = BazaarStatus.available

    _normalize_whatsapp = field_validator("whatsapp", mode="before")(_whatsapp)


class BazaarItemUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    details: str | None = Field(default=None, max_length=300)
    price_cents: int | None = Field(default=None, ge=1, le=2_147_483_647)  # sent as null = a combinar
    whatsapp: str | None = Field(default=None, max_length=20)  # null or "" = the bazar's default
    status: BazaarStatus | None = None

    _normalize_whatsapp = field_validator("whatsapp", mode="before")(_whatsapp)


class BazaarItemRead(BazaarItemBase):
    id: uuid.UUID
    slug: str
    status: BazaarStatus
    sold_at: datetime | None
    created_at: datetime
    updated_at: datetime
    photos: list[PhotoRead] = []
    cover: PhotoRead | None = None
