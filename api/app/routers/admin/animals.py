"""Animais (admin)."""

import uuid

from fastapi import HTTPException, Response, status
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
from app.models.adoption import Adoption, AdoptionCreate, AdoptionRead
from app.models.animal import (
    Animal,
    AnimalAdminRead,
    AnimalCreate,
    AnimalStatus,
    AnimalUpdate,
    check_species_fields,
)
from app.models.foster_stay import FosterStart, FosterStay, FosterStayRead
from app.models.fundraiser import Fundraiser
from app.models.photo import Photo, PhotoAdminRead
from app.models.timeline import TimelineEntry, TimelineRead, TimelineType
from app.photos import photo_admin_read
from app.queries import admin_animal_items, missing_for_adoption, timeline_reads
from app.relations import (
    active_adoption,
    add_entry,
    adopted_text,
    check_relations,
    lock_animal,
    open_stay,
    start_stay,
    usable_person,
)
from app.routers.admin import admin_router
from app.routers.admin.adoptions import adoption_read, check_term
from app.routers.admin.foster_stays import stay_read
from app.timeutil import day_at_noon, utcnow

router = admin_router("/animals")


def _animal_children(session: Session, animal: Animal) -> list:
    q = {"execution_options": INCLUDE_DELETED}
    return [
        *session.exec(select(Photo).where(Photo.animal_id == animal.id), **q),
        *session.exec(select(TimelineEntry).where(TimelineEntry.animal_id == animal.id), **q),
        *session.exec(select(Fundraiser).where(Fundraiser.animal_id == animal.id), **q),
        *session.exec(select(Adoption).where(Adoption.animal_id == animal.id), **q),
        *session.exec(select(FosterStay).where(FosterStay.animal_id == animal.id), **q),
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
    if animal.purged_at is not None:
        raise conflict("O prazo da Lixeira terminou para este animal.")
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


@router.post("/{animal_id}/adoptions", response_model=AdoptionRead, status_code=status.HTTP_201_CREATED)
def register_adoption(animal_id: uuid.UUID, body: AdoptionCreate, session: SessionDep):
    """Registrar adoção (spec §5), in one locked transaction: the adoption,
    status Adotado, the open stay closed, and a public "Adotado(a)!" entry
    with no person data. Retrying the same request returns the same adoption."""
    animal = lock_animal(session, animal_id)
    person = usable_person(session, body.person_id)
    adopted_at = day_at_noon(body.adopted_at)
    current = active_adoption(session, animal.id)
    if current is not None:
        if current.person_id == person.id and current.adopted_at == adopted_at:
            return adoption_read(session, current)
        raise conflict(f"{animal.name} já tem uma adoção ativa.")
    if animal.status == AnimalStatus.deceased:
        raise conflict(f"{animal.name} está com status Óbito.")
    missing = missing_for_adoption(person)
    if missing:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            {"message": "Faltam dados do adotante.", "missing": missing},
        )
    if not body.consent:
        raise unprocessable("Registre o consentimento do adotante para guardar os dados.")
    check_term(session, body.term_file_id)
    stay = open_stay(session, animal.id)
    if stay is not None:
        if adopted_at < stay.started_at:
            raise unprocessable("A adoção não pode ser antes do início do LT atual.")
        stay.ended_at = adopted_at
        session.add(stay)
    person.consent_at = utcnow()
    session.add(person)
    adoption = Adoption.model_validate(
        body.model_dump(exclude={"consent", "adopted_at"}),
        update={"animal_id": animal.id, "adopted_at": adopted_at},
    )
    session.add(adoption)
    add_entry(
        session,
        animal,
        occurred_at=adopted_at,
        type_=TimelineType.adoption,
        text=adopted_text(animal),
        new_status=AnimalStatus.adopted,
        source=adoption,
    )
    check_relations(session, animal)
    session.commit()
    session.refresh(adoption)
    return adoption_read(session, adoption)


@router.post("/{animal_id}/foster", response_model=FosterStayRead, status_code=status.HTTP_201_CREATED)
def open_foster_stay(animal_id: uuid.UUID, body: FosterStart, session: SessionDep):
    """Em LT / Mudança de LT (spec §5). A stay with someone else is closed at
    the new start. Retrying the same request returns the same stay."""
    animal = lock_animal(session, animal_id)
    person = usable_person(session, body.person_id)
    started_at = day_at_noon(body.started_at)
    if active_adoption(session, animal.id) is not None:
        raise conflict(f"{animal.name} tem uma adoção ativa: use Registrar devolução.")
    if animal.status == AnimalStatus.deceased:
        raise conflict(f"{animal.name} está com status Óbito.")
    current = open_stay(session, animal.id)
    if current is not None and current.person_id == person.id:
        if current.started_at == started_at:
            return stay_read(session, current)
        raise conflict(f"{animal.name} já está nesse LT.")
    stay = start_stay(session, animal, person, started_at)
    add_entry(
        session,
        animal,
        occurred_at=started_at,
        type_=TimelineType.foster_change,
        text="Mudou de LT" if current is not None else "Foi para um LT",
        new_status=AnimalStatus.in_foster,
        source=stay,
    )
    check_relations(session, animal)
    session.commit()
    session.refresh(stay)
    return stay_read(session, stay)
