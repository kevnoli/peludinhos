"""Adoções: devolução, edição, exclusão e restauração (spec §5). "Registrar
adoção" is POST /api/admin/animals/{id}/adoptions."""

import uuid

from fastapi import Body, Response, status
from sqlmodel import Session, select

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
from app.models.adoption import Adoption, AdoptionRead, AdoptionReturn, AdoptionStatus, AdoptionUpdate
from app.models.animal import Animal, AnimalStatus, StatusChange
from app.models.private_file import PrivateFile, PrivateFileKind
from app.models.timeline import TimelineEntry, TimelineType
from app.queries import adoption_reads
from app.relations import (
    add_entry,
    apply_status_change,
    check_relations,
    lock_animal,
    start_stay,
    usable_person,
)
from app.routers.admin import admin_router
from app.timeutil import day_at_noon

router = admin_router("/adoptions")

NO_BODY = Body(default_factory=StatusChange)


def adoption_read(session: Session, adoption: Adoption) -> AdoptionRead:
    return adoption_reads(session, [adoption])[0]


def check_term(session: Session, term_file_id: uuid.UUID | None) -> None:
    if term_file_id is None:
        return
    pf = session.get(PrivateFile, term_file_id, with_for_update=True)
    if pf is None or pf.kind != PrivateFileKind.adoption_term:
        raise unprocessable("Termo de adoção não encontrado.")


def adopted_entries(session: Session, adoption: Adoption, *, deleted: bool) -> list[TimelineEntry]:
    """The "Adotado(a)!" entry that Registrar adoção wrote for this adoption:
    same animal, type adoption, status Adotado, on the adoption date. On
    restore, only the one deleted together with it (same deleted_at)."""
    q = select(TimelineEntry).where(
        TimelineEntry.animal_id == adoption.animal_id,
        TimelineEntry.type == TimelineType.adoption,
        TimelineEntry.new_status == AnimalStatus.adopted,
        TimelineEntry.occurred_at == adoption.adopted_at,
    )
    if deleted:
        q = q.where(TimelineEntry.deleted_at == adoption.deleted_at).execution_options(**INCLUDE_DELETED)
    return list(session.exec(q))


@router.get("/{adoption_id}", response_model=AdoptionRead)
def get_adoption(adoption_id: uuid.UUID, session: SessionDep):
    return adoption_read(session, get_or_404(session, Adoption, adoption_id, msg="Adoção não encontrada."))


@router.patch("/{adoption_id}", response_model=AdoptionRead)
def update_adoption(adoption_id: uuid.UUID, body: AdoptionUpdate, session: SessionDep):
    adoption = get_or_404(session, Adoption, adoption_id, msg="Adoção não encontrada.")
    values = body.model_dump(exclude_unset=True)
    if "term_file_id" in values:
        check_term(session, values["term_file_id"])
    apply(adoption, values)
    session.add(adoption)
    session.commit()
    session.refresh(adoption)
    return adoption_read(session, adoption)


@router.post("/{adoption_id}/return", response_model=AdoptionRead)
def return_adoption(adoption_id: uuid.UUID, body: AdoptionReturn, session: SessionDep):
    """Registrar devolução: marks the adoption returned and sends the animal
    to a foster home, in one transaction. Retrying returns the recorded result."""
    adoption = get_or_404(session, Adoption, adoption_id, msg="Adoção não encontrada.")
    animal = lock_animal(session, adoption.animal_id)
    session.refresh(adoption)
    if adoption.status == AdoptionStatus.returned:
        return adoption_read(session, adoption)
    returned_at = day_at_noon(body.returned_at)
    if returned_at < adoption.adopted_at:
        raise unprocessable("A devolução não pode ser antes da adoção.")
    person = usable_person(session, body.foster_person_id)
    adoption.status = AdoptionStatus.returned
    adoption.returned_at = returned_at
    adoption.return_reason = body.return_reason or None
    session.add(adoption)
    session.flush()  # the adoption is no longer active before the stay opens
    start_stay(session, animal, person, returned_at)
    add_entry(
        session,
        animal,
        occurred_at=returned_at,
        type_=TimelineType.foster_change,
        text="Voltou para um LT",
        new_status=AnimalStatus.in_foster,
    )
    check_relations(session, animal)
    session.commit()
    session.refresh(adoption)
    return adoption_read(session, adoption)


@router.delete("/{adoption_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_adoption(adoption_id: uuid.UUID, session: SessionDep, body: StatusChange = NO_BODY):
    """Deleting the active adoption of an Adotado animal needs the new status
    in the body ("E agora a Luna está…?")."""
    adoption = get_or_404(session, Adoption, adoption_id, msg="Adoção não encontrada.")
    animal = lock_animal(session, adoption.animal_id)
    # A mistaken adoption takes its public "Adotado(a)!" entry with it.
    soft_delete(session, adoption, adopted_entries(session, adoption, deleted=False))
    apply_status_change(session, animal, body.status)
    session.commit()


@router.post("/{adoption_id}/restore", response_model=AdoptionRead)
def restore_adoption(adoption_id: uuid.UUID, session: SessionDep, body: StatusChange = NO_BODY):
    adoption = get_or_404(session, Adoption, adoption_id, deleted=True, msg="Adoção não encontrada.")
    if not alive(session, Animal, adoption.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    animal = lock_animal(session, adoption.animal_id)
    restore(session, adoption, adopted_entries(session, adoption, deleted=True))
    apply_status_change(session, animal, body.status)
    session.commit()
    session.refresh(adoption)
    return adoption_read(session, adoption)
