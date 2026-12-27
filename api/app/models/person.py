import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import field_validator
from sqlmodel import Field, SQLModel

from app.cpf import normalize as normalize_cpf
from app.models.mixins import TimestampMixin, ts_field, uuid_pk

ANONYMIZED_NAME = "Pessoa removida"
# What an adopter must have on file (spec §5).
ADOPTER_FIELDS = ("full_name", "whatsapp", "cpf", "street", "number", "neighborhood", "city", "cep")


def normalize_whatsapp(value: str) -> str:
    """Digits with the country code, as wa.me needs (spec §5)."""
    digits = re.sub(r"\D", "", value)
    if not digits:
        return ""
    if len(digits) in (10, 11):  # DDD + number, no country code
        digits = "55" + digits
    if not 12 <= len(digits) <= 15:
        raise ValueError("WhatsApp inválido: use DDD e número.")
    return digits


def optional_whatsapp(value):
    if not isinstance(value, str):
        return value
    return normalize_whatsapp(value) or None


def normalize_cep(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if digits and len(digits) != 8:
        raise ValueError("CEP inválido.")
    return digits


class PersonBase(SQLModel):
    full_name: str = Field(min_length=1, max_length=120)
    whatsapp: str = Field(default="", max_length=15)
    street: str = Field(default="", max_length=120)
    number: str = Field(default="", max_length=20)
    complement: str = Field(default="", max_length=80)
    neighborhood: str = Field(default="", max_length=80)
    city: str = Field(default="", max_length=80)
    cep: str = Field(default="", max_length=8)
    notes: str = Field(default="", max_length=4000)


class Person(PersonBase, TimestampMixin, table=True):
    """Adopters and foster homes (roles are derived from adoptions and
    foster_stays). Not soft-deleted: removal is the LGPD erasure (spec §7)."""

    __tablename__ = "people"

    id: uuid.UUID = uuid_pk()
    cpf_encrypted: str | None = None
    cpf_hash: str | None = Field(default=None, max_length=64, unique=True)
    consent_at: datetime | None = ts_field(default=None)
    anonymized_at: datetime | None = ts_field(default=None)


class _PersonInput(SQLModel):
    @field_validator("whatsapp", mode="before", check_fields=False)
    @classmethod
    def _whatsapp(cls, v):
        return normalize_whatsapp(v) if isinstance(v, str) else v

    @field_validator("cep", mode="before", check_fields=False)
    @classmethod
    def _cep(cls, v):
        return normalize_cep(v) if isinstance(v, str) else v

    @field_validator("cpf", mode="before", check_fields=False)
    @classmethod
    def _cpf(cls, v):
        if not isinstance(v, str):
            return v
        return normalize_cpf(v) if v.strip() else None

    @field_validator("full_name", mode="before", check_fields=False)
    @classmethod
    def _name(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


class PersonCreate(PersonBase, _PersonInput):
    cpf: str | None = None


class PersonUpdate(_PersonInput):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    whatsapp: str | None = Field(default=None, max_length=15)
    street: str | None = Field(default=None, max_length=120)
    number: str | None = Field(default=None, max_length=20)
    complement: str | None = Field(default=None, max_length=80)
    neighborhood: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=80)
    cep: str | None = Field(default=None, max_length=8)
    notes: str | None = Field(default=None, max_length=4000)
    cpf: str | None = None


class CpfQuery(_PersonInput):
    cpf: str


class CpfRead(SQLModel):
    cpf: str


class PersonRef(SQLModel):
    id: uuid.UUID
    full_name: str
    anonymized: bool = False


class PersonBadge(SQLModel):
    """A person's adoption or foster relationship with an animal."""

    kind: Literal["foster_current", "foster_past", "adopted", "adoption_returned"]
    animal_id: uuid.UUID
    animal_name: str
    animal_slug: str


class PersonListItem(SQLModel):
    id: uuid.UUID
    full_name: str
    whatsapp: str
    neighborhood: str
    cpf_masked: str | None
    anonymized_at: datetime | None
    badges: list[PersonBadge] = []


class PersonRead(PersonBase):
    id: uuid.UUID
    cpf_masked: str | None
    missing_for_adoption: list[str]
    consent_at: datetime | None
    anonymized_at: datetime | None
    created_at: datetime
    updated_at: datetime
