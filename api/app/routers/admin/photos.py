"""Upload e edição de fotos (spec §9)."""

import uuid
from typing import Annotated

from fastapi import File, Form, HTTPException, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlmodel import Session, col, select

from app.config import config
from app.crud import (
    RESTORE_PARENT_FIRST,
    alive,
    apply,
    conflict,
    get_or_404,
    restore,
    soft_delete,
    unprocessable,
)
from app.db import INCLUDE_DELETED, SessionDep
from app.models.animal import Animal
from app.models.bazaar import MAX_BAZAAR_PHOTOS, BazaarItem
from app.models.expense import Expense
from app.models.photo import GALLERY_KINDS, Photo, PhotoAdminRead, PhotoOwnerKind, PhotoUpdate
from app.models.timeline import TimelineEntry
from app.photos import BadImage, is_pdf, photo_admin_read, process_upload, store_pdf
from app.routers.admin import admin_router

router = admin_router("/photos")


async def read_limited(file: UploadFile) -> bytes:
    data = await file.read(config.max_upload_bytes + 1)
    if len(data) > config.max_upload_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Arquivo maior que 20 MB.")
    return data


def _gallery(session: Session, photo: Photo) -> list[Photo]:
    """The live gallery the photo belongs to (animal or bazaar item), in order."""
    if photo.owner_kind == PhotoOwnerKind.animal and photo.animal_id is not None:
        owner = Photo.animal_id == photo.animal_id
    elif photo.owner_kind == PhotoOwnerKind.bazaar and photo.bazaar_item_id is not None:
        owner = Photo.bazaar_item_id == photo.bazaar_item_id
    else:
        return []
    return list(
        session.exec(
            select(Photo)
            .where(owner, Photo.owner_kind == photo.owner_kind)
            .order_by(col(Photo.position).asc().nulls_last(), col(Photo.created_at))
        )
    )


def _photo_for_write(session: Session, photo_id: uuid.UUID, *, deleted: bool = False) -> Photo:
    photo = get_or_404(session, Photo, photo_id, deleted=deleted, msg="Foto não encontrada.")
    if photo.owner_kind == PhotoOwnerKind.receipt:
        # Coordinate with expense writes without changing how galleries are locked.
        session.refresh(photo, with_for_update=True)
        if not deleted and photo.deleted_at is not None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    return photo


@router.post("", response_model=PhotoAdminRead, status_code=status.HTTP_201_CREATED)
async def upload_photo(
    session: SessionDep,
    file: Annotated[UploadFile, File()],
    owner_kind: Annotated[PhotoOwnerKind, Form()],
    animal_id: Annotated[uuid.UUID | None, Form()] = None,
    bazaar_item_id: Annotated[uuid.UUID | None, Form()] = None,
    caption: Annotated[str, Form(max_length=300)] = "",
):
    """Gallery photos (animal or bazaar item) are public at once; timeline and
    receipt photos stay private until their entry or expense makes them public.
    A receipt may also be a PDF, rewritten without document metadata."""
    data = await read_limited(file)
    return await run_in_threadpool(_save_photo, session, data, owner_kind, animal_id, bazaar_item_id, caption)


def _save_photo(
    session: Session,
    data: bytes,
    owner_kind: PhotoOwnerKind,
    animal_id: uuid.UUID | None,
    bazaar_item_id: uuid.UUID | None,
    caption: str,
) -> PhotoAdminRead:
    if owner_kind == PhotoOwnerKind.bazaar:
        if bazaar_item_id is None or animal_id is not None:
            raise unprocessable("Informe o item do bazar.")
        get_or_404(session, BazaarItem, bazaar_item_id, lock=True, msg="Item não encontrado.")
    elif bazaar_item_id is not None:
        raise unprocessable("Só fotos do bazar pertencem a um item do bazar.")
    elif owner_kind in (PhotoOwnerKind.animal, PhotoOwnerKind.timeline):
        if animal_id is None:
            raise unprocessable("Informe o animal.")
        get_or_404(session, Animal, animal_id, lock=True, msg="Animal não encontrado.")
    elif animal_id is not None:
        raise unprocessable("Recibo não pertence a um animal.")
    photo = Photo(
        owner_kind=owner_kind,
        animal_id=animal_id,
        bazaar_item_id=bazaar_item_id,
        path="",
        width=0,
        height=0,
        caption=caption,
        is_public=owner_kind in GALLERY_KINDS,
    )
    existing = _gallery(session, photo)
    if owner_kind == PhotoOwnerKind.bazaar and len(existing) >= MAX_BAZAAR_PHOTOS:
        raise unprocessable(f"Cada item do bazar tem até {MAX_BAZAAR_PHOTOS} fotos.")
    if is_pdf(data):
        if owner_kind != PhotoOwnerKind.receipt:
            raise unprocessable("PDF só é aceito em recibos. Envie uma foto (JPEG, PNG, WebP ou HEIC).")
        try:
            photo.path, photo.is_pdf = store_pdf(data), True
        except BadImage as e:
            raise unprocessable(str(e)) from e
    else:
        try:
            photo.path, photo.width, photo.height = process_upload(data)
        except BadImage as e:
            if owner_kind == PhotoOwnerKind.receipt:
                raise unprocessable("Envie um PDF ou uma foto (JPEG, PNG, WebP ou HEIC).") from e
            raise unprocessable(str(e)) from e
    if owner_kind in GALLERY_KINDS:
        photo.position = max((p.position or 0 for p in existing), default=-1) + 1
        photo.is_cover = not any(p.is_cover for p in existing)
    session.add(photo)
    session.commit()
    session.refresh(photo)
    return photo_admin_read(photo)


@router.patch("/{photo_id}", response_model=PhotoAdminRead)
def update_photo(photo_id: uuid.UUID, body: PhotoUpdate, session: SessionDep):
    photo = _photo_for_write(session, photo_id)
    values = body.model_dump(exclude_unset=True)
    if (values.keys() & {"position", "is_cover"}) and photo.owner_kind not in GALLERY_KINDS:
        raise unprocessable("Ordem e capa são só para galerias (animal ou bazar).")
    if values.get("is_cover") is False:
        values.pop("is_cover")  # a cover is replaced, never just removed
    if values.get("is_cover"):
        for other in _gallery(session, photo):
            if other.is_cover and other.id != photo.id:
                other.is_cover = False
                session.add(other)
    apply(photo, values)
    session.add(photo)
    session.commit()
    session.refresh(photo)
    return photo_admin_read(photo)


@router.delete("/{photo_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_photo(photo_id: uuid.UUID, session: SessionDep):
    photo = _photo_for_write(session, photo_id)
    soft_delete(session, photo)
    if photo.is_cover:
        photo.is_cover = False
        rest = [p for p in _gallery(session, photo) if p.id != photo.id]
        if rest:
            rest[0].is_cover = True
            session.add(rest[0])
    session.commit()


@router.post("/{photo_id}/restore", response_model=PhotoAdminRead)
def restore_photo(photo_id: uuid.UUID, session: SessionDep):
    photo = _photo_for_write(session, photo_id, deleted=True)
    if photo.animal_id and not alive(session, Animal, photo.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    if photo.bazaar_item_id and not alive(session, BazaarItem, photo.bazaar_item_id):
        raise conflict("Restaure o item do bazar primeiro.")
    if photo.owner_kind == PhotoOwnerKind.bazaar and len(_gallery(session, photo)) >= MAX_BAZAAR_PHOTOS:
        raise conflict(f"O item já tem {MAX_BAZAAR_PHOTOS} fotos. Exclua uma antes de restaurar.")
    if photo.owner_kind == PhotoOwnerKind.timeline:
        entry = session.exec(
            select(TimelineEntry)
            .where(TimelineEntry.photo_id == photo.id)
            .execution_options(**INCLUDE_DELETED)
        ).first()
        if entry is not None and entry.deleted_at is not None:
            raise conflict("Restaure a atualização primeiro.")
        photo.is_public = entry.is_public if entry else False
    if photo.owner_kind == PhotoOwnerKind.receipt:
        expense = session.exec(
            select(Expense).where(Expense.receipt_photo_id == photo.id).execution_options(**INCLUDE_DELETED)
        ).first()
        if expense is not None and expense.deleted_at is not None:
            raise conflict("Restaure o gasto primeiro.")
        photo.is_public = expense.receipt_public if expense is not None else False
    restore(session, photo)
    if photo.owner_kind in GALLERY_KINDS and not any(p.is_cover for p in _gallery(session, photo)):
        photo.is_cover = True
    session.commit()
    session.refresh(photo)
    return photo_admin_read(photo)
