"""LTs: encerrar, excluir e restaurar estadias (spec §5). Opening one is
POST /api/admin/animals/{id}/foster."""

import uuid

from fastapi import Body, Response, status
from sqlmodel import Session

from app.crud import RESTORE_PARENT_FIRST, alive, conflict, get_or_404, restore, soft_delete, unprocessable
from app.db import SessionDep
from app.models.animal import FLOW_STATUSES, Animal, StatusChange
from app.models.foster_stay import FosterEnd, FosterStay, FosterStayRead
from app.models.timeline import TimelineEntry, TimelineType
from app.queries import stay_reads
from app.relations import add_entry, apply_status_change, check_relations, flow_entry, lock_animal
from app.routers.admin import admin_router
from app.timeutil import day_at_noon

router = admin_router("/foster-stays")

NO_BODY = Body(default_factory=StatusChange)
ENDED_TEXT = "Saiu do LT"
OPENED_TEXTS = ("Foi para um LT", "Mudou de LT", "Voltou para um LT")


def stay_entries(session: Session, stay: FosterStay, *, deleted: bool) -> list[TimelineEntry]:
    """The entries this stay wrote: "Foi para um LT" (or "Mudou de LT",
    "Voltou para um LT") when it opened, and "Saiu do LT" if it was ended
    (its last update; a stay closed by "Mudou de LT" wrote no exit)."""
    entries = flow_entry(
        session,
        stay,
        type_=TimelineType.foster_change,
        occurred_at=stay.started_at,
        texts=OPENED_TEXTS,
        written_at=stay.created_at,
        deleted=deleted,
    )
    if stay.ended_at is not None:
        entries += flow_entry(
            session,
            stay,
            type_=TimelineType.foster_change,
            occurred_at=stay.ended_at,
            texts=(ENDED_TEXT,),
            written_at=stay.updated_at,
            deleted=deleted,
        )
    return entries


def stay_read(session: Session, stay: FosterStay) -> FosterStayRead:
    return stay_reads(session, [stay])[0]


@router.get("/{stay_id}", response_model=FosterStayRead)
def get_stay(stay_id: uuid.UUID, session: SessionDep):
    return stay_read(session, get_or_404(session, FosterStay, stay_id, msg="LT não encontrado."))


@router.post("/{stay_id}/end", response_model=FosterStayRead)
def end_stay(stay_id: uuid.UUID, body: FosterEnd, session: SessionDep):
    """Ending a stay asks for the next status. Retrying returns the recorded result."""
    stay = get_or_404(session, FosterStay, stay_id, msg="LT não encontrado.")
    animal = lock_animal(session, stay.animal_id)
    session.refresh(stay)
    if stay.ended_at is not None:
        return stay_read(session, stay)
    if body.next_status in FLOW_STATUSES:
        raise unprocessable("Depois do LT, escolha outro status (para adoção, use Registrar adoção).")
    ended_at = day_at_noon(body.ended_at)
    if ended_at < stay.started_at:
        raise unprocessable("O fim do LT não pode ser antes do início.")
    stay.ended_at = ended_at
    session.add(stay)
    add_entry(
        session,
        animal,
        occurred_at=ended_at,
        type_=TimelineType.foster_change,
        text=ENDED_TEXT,
        new_status=body.next_status,
    )
    check_relations(session, animal)
    session.commit()
    session.refresh(stay)
    return stay_read(session, stay)


@router.delete("/{stay_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_stay(stay_id: uuid.UUID, session: SessionDep, body: StatusChange = NO_BODY):
    stay = get_or_404(session, FosterStay, stay_id, msg="LT não encontrado.")
    animal = lock_animal(session, stay.animal_id)
    # A mistaken stay takes its public entries with it.
    soft_delete(session, stay, stay_entries(session, stay, deleted=False))
    apply_status_change(session, animal, body.status)
    session.commit()


@router.post("/{stay_id}/restore", response_model=FosterStayRead)
def restore_stay(stay_id: uuid.UUID, session: SessionDep, body: StatusChange = NO_BODY):
    stay = get_or_404(session, FosterStay, stay_id, deleted=True, msg="LT não encontrado.")
    if not alive(session, Animal, stay.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    animal = lock_animal(session, stay.animal_id)
    restore(session, stay, stay_entries(session, stay, deleted=True))
    apply_status_change(session, animal, body.status)
    session.commit()
    session.refresh(stay)
    return stay_read(session, stay)
