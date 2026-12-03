"""Animais (admin)."""

import uuid

from fastapi import Response, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.crud import (
    apply,
    conflict,
    get_or_404,
    restore,
    row_values,
    slugify,
    soft_delete,
    unprocessable,
)
from app.db import INCLUDE_DELETED, SessionDep
from app.models.animal import Animal, AnimalAdminRead, AnimalCreate, AnimalUpdate, check_species_fields
from app.models.fundraiser import Fundraiser
from app.models.photo import Photo, PhotoAdminRead
from app.models.timeline import TimelineEntry, TimelineRead
from app.photos import photo_admin_read
from app.queries import admin_animal_items, timeline_reads
from app.routers.admin import admin_router

router = admin_router("/animals")


def _animal_children(session: Session, animal: Animal) -> list:
    q = {"execution_options": INCLUDE_DELETED}
    return [
        *session.exec(select(Photo).where(Photo.animal_id == animal.id), **q),
        *session.exec(select(TimelineEntry).where(TimelineEntry.animal_id == animal.id), **q),
        *session.exec(select(Fundraiser).where(Fundraiser.animal_id == animal.id), **q),
    ]


def _admin_animal(session: Session, animal: Animal) -> AnimalAdminRead:
    return admin_animal_items(session, [animal])[0]


def _unique_slug(session: Session, name: str) -> str:
    base = slugify(name)[:70]
    taken = set(
        session.exec(
            select(Animal.slug).where(col(Animal.slug).startswith(base)).execution_options(**INCLUDE_DELETED)
        )
    )
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


@router.get("", response_model=list[AnimalAdminRead])
def admin_list_animals(session: SessionDep):
    animals = list(session.exec(select(Animal).order_by(col(Animal.rescued_at).desc())))
    return admin_animal_items(session, animals)


@router.get("/{animal_id}", response_model=AnimalAdminRead)
def admin_get_animal(animal_id: uuid.UUID, session: SessionDep):
    return _admin_animal(session, get_or_404(session, Animal, animal_id))


@router.post("", response_model=AnimalAdminRead, status_code=status.HTTP_201_CREATED)
def create_animal(body: AnimalCreate, session: SessionDep):
    animal = Animal.model_validate(row_values(body), update={"slug": _unique_slug(session, body.name)})
    animal.traits = body.traits.model_dump()
    session.add(animal)
    try:
        session.commit()
    except IntegrityError as e:  # a concurrent create took the slug
        session.rollback()
        raise conflict("Tente de novo: outro animal acabou de ser criado com esse nome.") from e
    session.refresh(animal)
    return _admin_animal(session, animal)


@router.patch("/{animal_id}", response_model=AnimalAdminRead)
def update_animal(animal_id: uuid.UUID, body: AnimalUpdate, session: SessionDep):
    animal = get_or_404(session, Animal, animal_id, lock=True)
    values = row_values(body, exclude_unset=True)
    if "traits" in values:
        values["traits"] = body.traits.model_dump() if body.traits else {}
    apply(animal, values)
    try:
        check_species_fields(animal.species, animal.size, animal.fiv_felv)
    except ValueError as e:
        raise unprocessable(str(e)) from e
    session.add(animal)
    session.commit()
    session.refresh(animal)
    return _admin_animal(session, animal)


@router.delete("/{animal_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_animal(animal_id: uuid.UUID, session: SessionDep):
    animal = get_or_404(session, Animal, animal_id, lock=True)
    soft_delete(session, animal, _animal_children(session, animal))
    session.commit()


@router.post("/{animal_id}/restore", response_model=AnimalAdminRead)
def restore_animal(animal_id: uuid.UUID, session: SessionDep):
    animal = get_or_404(session, Animal, animal_id, deleted=True, lock=True)
    restore(session, animal, _animal_children(session, animal))
    session.commit()
    session.refresh(animal)
    return _admin_animal(session, animal)


@router.get("/{animal_id}/timeline", response_model=list[TimelineRead])
def admin_animal_timeline(animal_id: uuid.UUID, session: SessionDep):
    get_or_404(session, Animal, animal_id)
    entries = session.exec(
        select(TimelineEntry)
        .where(TimelineEntry.animal_id == animal_id)
        .order_by(col(TimelineEntry.occurred_at).desc(), col(TimelineEntry.created_at).desc())
    )
    return timeline_reads(session, list(entries), admin=True)


@router.get("/{animal_id}/photos", response_model=list[PhotoAdminRead])
def admin_animal_photos(animal_id: uuid.UUID, session: SessionDep):
    """Every live photo of the animal: gallery and timeline ones."""
    get_or_404(session, Animal, animal_id)
    rows = session.exec(
        select(Photo)
        .where(Photo.animal_id == animal_id)
        .order_by(col(Photo.position).asc().nulls_last(), col(Photo.created_at))
    )
    return [photo_admin_read(p) for p in rows]
