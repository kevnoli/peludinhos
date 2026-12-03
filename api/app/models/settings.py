from sqlmodel import Field, SQLModel

from app.models.mixins import TimestampMixin


class SettingsBase(SQLModel):
    pix_key: str = Field(default="", max_length=100)
    pix_holder: str = Field(default="", max_length=25)  # BR Code limit
    pix_city: str = Field(default="VITORIA DA CONQ", max_length=15)  # BR Code limit
    adoption_contact_name: str = Field(default="", max_length=80)
    adoption_contact_phone: str = Field(default="", max_length=20)
    bazar_whatsapp: str | None = Field(default=None, max_length=20)  # null = adoption contact (v1.1)
    instagram: str = Field(default="", max_length=60)
    group_link: str = Field(default="", max_length=200)


class AppSettings(SettingsBase, TimestampMixin, table=True):
    """Single row (id = 1)."""

    __tablename__ = "settings"

    id: int = Field(default=1, primary_key=True, sa_column_kwargs={"autoincrement": False})


class SettingsRead(SettingsBase):
    pass


class SettingsUpdate(SettingsBase):
    pass
