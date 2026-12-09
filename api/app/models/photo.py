import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, String
from sqlmodel import Field, SQLModel

from app.models.mixins import SoftDeleteMixin, TimestampMixin, uuid_pk


class PhotoOwnerKind(StrEnum):
    animal = "animal"  # the animal's gallery
    timeline = "timeline"  # attached to a timeline entry (doesn't join the gallery)
    receipt = "receipt"  # linked from expenses.receipt_photo_id (phase 3)
    bazaar = "bazaar"  # a bazaar item's gallery


# Kinds with an ordered gallery and a cover.
GALLERY_KINDS = (PhotoOwnerKind.animal, PhotoOwnerKind.bazaar)


class PhotoBase(SQLModel):
    caption: str = Field(default="", max_length=300)


class Photo(PhotoBase, TimestampMixin, SoftDeleteMixin, table=True):
    """Files are `{path}.webp` (1600px), `{path}_480.webp` and `{path}.jpg`
    (1200px, link previews), or a single `{path}.pdf` for a PDF receipt. Which
    folder holds them follows the photo's state (app.photos); `path` itself
    never changes."""

    __tablename__ = "photos"
    __table_args__ = (
        CheckConstraint(
            "(owner_kind IN ('animal', 'timeline')) = (animal_id IS NOT NULL)",
            name="photos_owner_fk_matches_kind",
        ),
        CheckConstraint(
            "(owner_kind = 'bazaar') = (bazaar_item_id IS NOT NULL)",
            name="photos_bazaar_fk_matches_kind",
        ),
        CheckConstraint(
            "owner_kind IN ('animal', 'bazaar') OR (position IS NULL AND NOT is_cover)",
            name="photos_gallery_fields_only_for_gallery",
        ),
        CheckConstraint("owner_kind = 'receipt' OR NOT is_pdf", name="photos_pdf_only_for_receipts"),
    )

    id: uuid.UUID = uuid_pk()
    owner_kind: PhotoOwnerKind = Field(sa_type=String(20))
    animal_id: uuid.UUID | None = Field(default=None, foreign_key="animals.id", index=True)
    bazaar_item_id: uuid.UUID | None = Field(default=None, foreign_key="bazaar_items.id", index=True)
    path: str = Field(max_length=64, unique=True)
    width: int
    height: int
    position: int | None = None
    is_cover: bool = False
    is_public: bool = True
    is_pdf: bool = False  # a receipt sent as PDF: no variants, width and height are 0


class PhotoRead(PhotoBase):
    id: uuid.UUID
    url: str
    thumb_url: str
    width: int
    height: int
    is_cover: bool = False
    position: int | None = None
    is_pdf: bool = False


class PhotoAdminRead(PhotoRead):
    owner_kind: PhotoOwnerKind
    animal_id: uuid.UUID | None
    bazaar_item_id: uuid.UUID | None
    is_public: bool


class PhotoUpdate(SQLModel):
    caption: str | None = Field(default=None, max_length=300)
    position: int | None = None
    is_cover: bool | None = None
