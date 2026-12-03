"""Linha do tempo: registros e mudanças de status (spec §5)."""

import uuid

from fastapi import Response, status
from sqlmodel import Session, select

from app.crud import (
    RESTORE_PARENT_FIRST,
    alive,
    apply,
    conflict,
    get_or_404,
    restore,
    row_values,
    soft_delete,
    unprocessable,
)
from app.db import INCLUDE_DELETED, SessionDep
from app.models.animal import FLOW_STATUSES, Animal, AnimalStatus
from app.models.photo import Photo, PhotoOwnerKind
from app.models.timeline import TimelineCreate, TimelineEntry, TimelineRead, TimelineUpdate
from app.queries import timeline_reads
from app.routers.admin import admin_router

router = admin_router("/timeline")


def _check_status_change(animal: Animal, new_status: AnimalStatus | None) -> None:
    """Spec §5: Adotado and Em LT have their own flows; leaving Adotado is
    only through devolução or Óbito."""
    if new_status is None:
        return
    if new_status in FLOW_STATUSES:
        raise unprocessable("Use Registrar adoção ou Mudança de LT para esse status.")
    if animal.status == AnimalStatus.adopted and new_status != AnimalStatus.deceased:
        raise conflict(f"{animal.name} está adotado(a): use Registrar devolução.")


def _attach_photo(session: Session, entry: TimelineEntry, photo_id: uuid.UUID | None) -> None:
    if photo_id is None:
        return
    photo = get_or_404(session, Photo, photo_id, msg="Foto não encontrada.")
    if photo.owner_kind != PhotoOwnerKind.timeline or photo.animal_id != entry.animal_id:
        raise unprocessable("Essa foto não é de uma atualização deste animal.")
    other = session.exec(
        select(TimelineEntry.id)
        .where(TimelineEntry.photo_id == photo_id, TimelineEntry.id != entry.id)
        .execution_options(**INCLUDE_DELETED)
    ).first()
    if other is not None:
        raise conflict("Essa foto já está em outra atualização.")
    photo.is_public = entry.is_public
    session.add(photo)


def _entry_read(session: Session, entry: TimelineEntry) -> TimelineRead:
    return timeline_reads(session, [entry], admin=True)[0]


@router.post("", response_model=TimelineRead, status_code=status.HTTP_201_CREATED)
def create_entry(body: TimelineCreate, session: SessionDep):
    animal = get_or_404(session, Animal, body.animal_id, lock=True, msg="Animal não encontrado.")
    _check_status_change(animal, body.new_status)
    entry = TimelineEntry.model_validate(row_values(body))
    _attach_photo(session, entry, body.photo_id)
    if body.new_status is not None:
        # The action sets the status, whatever the entry's date (spec §5).
        animal.status = body.new_status
        session.add(animal)
        # TODO(phase 2): Óbito also closes any open foster stay.
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)


@router.patch("/{entry_id}", response_model=TimelineRead)
def update_entry(entry_id: uuid.UUID, body: TimelineUpdate, session: SessionDep):
    entry = get_or_404(session, TimelineEntry, entry_id)
    values = row_values(body, exclude_unset=True)
    old_photo_id = entry.photo_id
    apply(entry, values)
    if "photo_id" in values and old_photo_id and old_photo_id != entry.photo_id:
        # A replaced photo goes with the entry's history: deleted, restorable.
        old = session.exec(select(Photo).where(Photo.id == old_photo_id)).first()
        if old is not None:
            soft_delete(session, old)
    if entry.photo_id and ("photo_id" in values or "is_public" in values):
        _attach_photo(session, entry, entry.photo_id)
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)


def _entry_photo(session: Session, entry: TimelineEntry) -> list[Photo]:
    if entry.photo_id is None:
        return []
    photo = session.exec(
        select(Photo).where(Photo.id == entry.photo_id).execution_options(**INCLUDE_DELETED)
    ).first()
    return [photo] if photo else []


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_entry(entry_id: uuid.UUID, session: SessionDep):
    """Deleting an entry doesn't undo its status change: the status is the
    animal's, and changes only through a new entry or a flow."""
    entry = get_or_404(session, TimelineEntry, entry_id)
    soft_delete(session, entry, _entry_photo(session, entry))
    session.commit()


@router.post("/{entry_id}/restore", response_model=TimelineRead)
def restore_entry(entry_id: uuid.UUID, session: SessionDep):
    entry = get_or_404(session, TimelineEntry, entry_id, deleted=True)
    if not alive(session, Animal, entry.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    restore(session, entry, _entry_photo(session, entry))
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)
