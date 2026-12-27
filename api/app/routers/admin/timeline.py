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
from app.models.adoption import Adoption
from app.models.animal import Animal, AnimalStatus
from app.models.foster_stay import FosterStay
from app.models.photo import Photo, PhotoOwnerKind
from app.models.timeline import TimelineCreate, TimelineEntry, TimelineRead, TimelineUpdate
from app.queries import timeline_reads
from app.relations import check_relations, check_status_from_timeline, close_stay_on_death
from app.routers.admin import admin_router

router = admin_router("/timeline")


def _attach_photo(session: Session, entry: TimelineEntry, photo_id: uuid.UUID | None) -> None:
    if photo_id is None:
        return
    photo = get_or_404(session, Photo, photo_id, lock=True, msg="Foto não encontrada.")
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
    check_status_from_timeline(animal, body.new_status)
    entry = TimelineEntry.model_validate(row_values(body))
    _attach_photo(session, entry, body.photo_id)
    if body.new_status is not None:
        # The action sets the status, whatever the entry's date (spec §5).
        animal.status = body.new_status
        session.add(animal)
        if body.new_status == AnimalStatus.deceased:
            close_stay_on_death(session, animal, entry.occurred_at)
    session.add(entry)
    check_relations(session, animal)
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)


@router.patch("/{entry_id}", response_model=TimelineRead)
def update_entry(entry_id: uuid.UUID, body: TimelineUpdate, session: SessionDep):
    entry = get_or_404(session, TimelineEntry, entry_id, lock=True)
    values = row_values(body, exclude_unset=True)
    old_photo_id = entry.photo_id
    new_photo_id = values.pop("photo_id", old_photo_id)
    apply(entry, values)
    if new_photo_id and (new_photo_id != old_photo_id or "is_public" in values):
        _attach_photo(session, entry, new_photo_id)
    entry.photo_id = new_photo_id
    if old_photo_id and old_photo_id != new_photo_id:
        # A replaced photo goes with the entry's history: deleted, restorable.
        old = session.exec(select(Photo).where(Photo.id == old_photo_id)).first()
        if old is not None:
            soft_delete(session, old)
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
    entry = get_or_404(session, TimelineEntry, entry_id, lock=True)
    soft_delete(session, entry, _entry_photo(session, entry))
    session.commit()


@router.post("/{entry_id}/restore", response_model=TimelineRead)
def restore_entry(entry_id: uuid.UUID, session: SessionDep):
    entry = get_or_404(session, TimelineEntry, entry_id, deleted=True)
    if not alive(session, Animal, entry.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    if entry.adoption_id and not alive(session, Adoption, entry.adoption_id):
        raise conflict("Restaure a adoção primeiro.")
    if entry.foster_stay_id and not alive(session, FosterStay, entry.foster_stay_id):
        raise conflict("Restaure o LT primeiro.")
    restore(session, entry, _entry_photo(session, entry))
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)
