import re

from pydantic import field_validator
from sqlmodel import Field, SQLModel

from app.models.mixins import TimestampMixin
from app.models.person import optional_whatsapp


class SettingsBase(SQLModel):
    pix_key: str = Field(default="", max_length=100)
    # Shown in full; the Pix payload cuts it to the BR Code's 25 characters.
    pix_holder: str = Field(default="", max_length=120)
    pix_city: str = Field(default="VITORIA DA CONQ", max_length=15)  # BR Code limit
    adoption_contact_name: str = Field(default="", max_length=80)
    adoption_contact_phone: str = Field(default="", max_length=20)
    bazar_whatsapp: str | None = Field(default=None, max_length=20)  # null = adoption contact (spec §6)
    instagram: str = Field(default="", max_length=60)
    group_link: str = Field(default="", max_length=200)


class AppSettings(SettingsBase, TimestampMixin, table=True):
    """Single row (id = 1)."""

    __tablename__ = "settings"

    id: int = Field(default=1, primary_key=True, sa_column_kwargs={"autoincrement": False})


class SettingsRead(SettingsBase):
    pass


# A group invite: the code, plus the optional query WhatsApp adds when sharing.
# Anything else (a link pasted twice, a timestamp copied along) is refused.
GROUP_LINK = re.compile(r"https://chat\.whatsapp\.com/[A-Za-z0-9]{10,40}(\?[A-Za-z0-9_=&.-]*)?")


class SettingsUpdate(SettingsBase):
    @field_validator("pix_key")
    @classmethod
    def _pix_key(cls, value: str) -> str:
        key = value.strip()
        if key and not re.fullmatch(r"[!-~]{1,77}", key):
            raise ValueError("Chave Pix inválida. Use até 77 caracteres sem espaços ou acentos.")
        return key

    _bazar_whatsapp = field_validator("bazar_whatsapp", mode="before")(optional_whatsapp)

    @field_validator("group_link", mode="before")
    @classmethod
    def _group_link(cls, v):
        if not isinstance(v, str):
            return v
        v = v.strip()
        if v and not GROUP_LINK.fullmatch(v):
            raise ValueError("Cole só o link do grupo, no formato https://chat.whatsapp.com/…")
        return v
