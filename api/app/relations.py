"""Who the animal is with, and the status rules that keep it consistent
(spec §5). Used by the adoption and foster routes, the timeline and the CLI.

Every flow locks the animal row first. After a flow changes rows,
`check_relations` verifies both ways: Adotado needs an active adoption, an
active adoption needs Adotado or Óbito, Em LT needs an open stay, and an
active adoption and an open stay can't coexist.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.crud import conflict, get_or_404, unprocessable
from app.db import INCLUDE_DELETED
from app.models.adoption import Adoption, AdoptionStatus
from app.models.animal import FLOW_STATUSES, Animal, AnimalStatus, Sex
from app.models.foster_stay import FosterStay
from app.models.person import Person
from app.models.timeline import TimelineEntry, TimelineType
from app.timeutil import day_at_noon, local_day, utcnow


def lock_animal(session: Session, animal_id: uuid.UUID) -> Animal:
    return get_or_404(session, Animal, animal_id, lock=True, msg="Animal não encontrado.")


def active_adoption(session: Session, animal_id: uuid.UUID) -> Adoption | None:
    return session.exec(
        select(Adoption).where(Adoption.animal_id == animal_id, Adoption.status == AdoptionStatus.active)
    ).first()


def open_stay(session: Session, animal_id: uuid.UUID) -> FosterStay | None:
    return session.exec(
        select(FosterStay).where(FosterStay.animal_id == animal_id, col(FosterStay.ended_at).is_(None))
    ).first()


# An entry a flow wrote is created in the same request as the flow's record.
SAME_REQUEST = timedelta(minutes=1)


def flow_entry(
    session: Session,
    record: Adoption | FosterStay,
    *,
    type_: TimelineType,
    occurred_at: datetime,
    deleted: bool,
    text: str | None = None,
) -> list[TimelineEntry]:
    """The public entry a flow wrote for `record` (Registrar adoção's
    "Adotado(a)!", an LT's "Foi para um LT" / "Mudou de LT"): same animal,
    type and day, created with the record (the nearest such entry, so another
    flow on the same day keeps its own). Deleted: only the one deleted with it."""
    q = select(TimelineEntry).where(
        TimelineEntry.animal_id == record.animal_id,
        TimelineEntry.type == type_,
        TimelineEntry.occurred_at == occurred_at,
    )
    if text is not None:
        q = q.where(TimelineEntry.text == text)
    if deleted:
        q = q.where(TimelineEntry.deleted_at == record.deleted_at).execution_options(**INCLUDE_DELETED)
    if text is not None:  # a closing entry: written later, when the flow ended
        return list(session.exec(q.limit(1)))
    near = [e for e in session.exec(q) if abs(e.created_at - record.created_at) <= SAME_REQUEST]
    return sorted(near, key=lambda e: abs(e.created_at - record.created_at))[:1]


def usable_person(session: Session, person_id: uuid.UUID) -> Person:
    person = get_or_404(session, Person, person_id, msg="Pessoa não encontrada.")
    if person.anonymized_at is not None:
        raise unprocessable("Essa pessoa foi removida (LGPD) e não pode ser escolhida.")
    return person


def has_history(session: Session, person_id: uuid.UUID) -> bool:
    """Any adoption or stay, deleted ones included (spec §5)."""
    for model in (Adoption, FosterStay):
        row = session.exec(
            select(model.id).where(model.person_id == person_id).execution_options(**INCLUDE_DELETED)
        ).first()
        if row is not None:
            return True
    return False


def add_entry(
    session: Session,
    animal: Animal,
    *,
    occurred_at: datetime,
    type_: TimelineType,
    text: str = "",
    new_status: AnimalStatus | None = None,
) -> TimelineEntry:
    """A public entry written by a flow. Never carries a person's data."""
    if new_status == animal.status:
        new_status = None
    entry = TimelineEntry(
        animal_id=animal.id,
        occurred_at=occurred_at,
        type=type_,
        text=text,
        new_status=new_status,
        is_public=True,
    )
    if new_status is not None:
        animal.status = new_status
        session.add(animal)
    session.add(entry)
    return entry


def adopted_text(animal: Animal) -> str:
    return "Adotada!" if animal.sex == Sex.female else "Adotado!"


def today_noon() -> datetime:
    return day_at_noon(local_day(utcnow()))


def check_relations(session: Session, animal: Animal, *, status_given: bool = True) -> None:
    """Verify the animal's status against its relationships after a change.
    `status_given=False` words the error as "informe o novo status"."""
    name = animal.name  # read before a failed flush expires the row
    try:
        session.flush()
    except IntegrityError as e:
        raise conflict(_unique_message(e, name)) from e
    adoption = active_adoption(session, animal.id)
    stay = open_stay(session, animal.id)
    status = animal.status
    problem = None
    if adoption is not None and stay is not None:
        problem = f"{animal.name} não pode ter adoção ativa e LT aberto ao mesmo tempo."
    elif status == AnimalStatus.adopted and adoption is None:
        problem = f"{animal.name} ficaria Adotado(a) sem uma adoção ativa."
    elif adoption is not None and status not in (AnimalStatus.adopted, AnimalStatus.deceased):
        problem = f"{animal.name} tem uma adoção ativa: o status precisa ser Adotado ou Óbito."
    elif status == AnimalStatus.in_foster and stay is None:
        problem = f"{animal.name} ficaria Em LT sem um LT aberto."
    if problem:
        if not status_given:
            problem += " Informe o novo status."
        raise conflict(problem)


def _unique_message(e: IntegrityError, name: str) -> str:
    text = str(e.orig)
    if "uq_adoptions_one_active" in text:
        return f"{name} já tem uma adoção ativa: encerre-a antes de restaurar esta."
    if "uq_foster_stays_one_open" in text:
        return f"{name} já tem um LT aberto: encerre-o antes de restaurar este."
    return "Conflito com outro registro."


def apply_status_change(session: Session, animal: Animal, status: AnimalStatus | None) -> None:
    """For deleting or restoring an adoption or stay (spec §5): the new status
    comes in the same request, is applied with its timeline entry, and the
    result is checked both ways."""
    if status is not None and status != animal.status:
        add_entry(session, animal, occurred_at=today_noon(), type_=TimelineType.update, new_status=status)
    check_relations(session, animal, status_given=status is not None)


def check_status_from_timeline(animal: Animal, new_status: AnimalStatus | None) -> None:
    """Timeline entries can't set Adotado or Em LT, and Adotado is left only
    by devolução or Óbito."""
    if new_status is None:
        return
    if new_status in FLOW_STATUSES:
        raise unprocessable("Use Registrar adoção ou Mudança de LT para esse status.")
    if animal.status == AnimalStatus.adopted and new_status != AnimalStatus.deceased:
        raise conflict(f"{animal.name} está adotado(a): use Registrar devolução.")


def close_stay_on_death(session: Session, animal: Animal, at: datetime) -> None:
    stay = open_stay(session, animal.id)
    if stay is not None:
        stay.ended_at = max(at, stay.started_at)
        session.add(stay)


def start_stay(session: Session, animal: Animal, person: Person, started_at: datetime) -> FosterStay:
    """Open a stay, closing the current one (with another person) at the new start."""
    current = open_stay(session, animal.id)
    if current is not None:
        if started_at < current.started_at:
            raise unprocessable("O novo LT não pode começar antes do LT atual.")
        current.ended_at = started_at
        session.add(current)
        session.flush()  # free the "one open stay" index before inserting
    stay = FosterStay(animal_id=animal.id, person_id=person.id, started_at=started_at)
    session.add(stay)
    return stay
