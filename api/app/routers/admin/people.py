"""Pessoas: adopters and foster homes (spec §5, §7). Admin only. The CPF never
appears in a URL; it's looked up with POST find-by-cpf."""

import uuid

from fastapi import HTTPException, Response, status
from sqlmodel import Session, col, select

from app import cpf
from app.crud import apply, conflict, get_or_404
from app.db import SessionDep, audit
from app.erasure import ErasureError, erase_and_record
from app.models.adoption import PersonDetail
from app.models.person import CpfQuery, CpfRead, Person, PersonCreate, PersonListItem, PersonUpdate
from app.queries import person_detail, person_list_items
from app.relations import has_history
from app.routers.admin import admin_router

router = admin_router("/people")


def _cpf_conflict(session: Session, digits: str, *, except_id: uuid.UUID | None = None) -> None:
    other = session.exec(select(Person).where(Person.cpf_hash == cpf.blind_index(digits))).first()
    if other is not None and other.id != except_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"message": "Já existe uma pessoa com esse CPF.", "person_id": str(other.id)},
        )


def _set_cpf(person: Person, digits: str | None) -> None:
    person.cpf_encrypted = cpf.encrypt(digits) if digits else None
    person.cpf_hash = cpf.blind_index(digits) if digits else None


def _not_anonymized(person: Person) -> None:
    if person.anonymized_at is not None:
        raise conflict("Essa pessoa foi removida (LGPD).")


@router.get("", response_model=list[PersonListItem])
def list_people(session: SessionDep):
    """Everyone at once: the frontend filters by name and WhatsApp and by the
    derived roles (badges)."""
    people = list(session.exec(select(Person).order_by(col(Person.full_name))))
    return person_list_items(session, people)


@router.post("", response_model=PersonDetail, status_code=status.HTTP_201_CREATED)
def create_person(body: PersonCreate, session: SessionDep):
    if body.cpf:
        _cpf_conflict(session, body.cpf)
    person = Person.model_validate(body.model_dump(exclude={"cpf"}))
    _set_cpf(person, body.cpf)
    session.add(person)
    session.commit()
    session.refresh(person)
    return person_detail(session, person)


@router.post("/find-by-cpf", response_model=PersonListItem)
def find_by_cpf(body: CpfQuery, session: SessionDep):
    person = session.exec(select(Person).where(Person.cpf_hash == cpf.blind_index(body.cpf))).first()
    if person is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nenhuma pessoa com esse CPF.")
    return person_list_items(session, [person])[0]


@router.get("/{person_id}", response_model=PersonDetail)
def get_person(person_id: uuid.UUID, session: SessionDep):
    return person_detail(session, get_or_404(session, Person, person_id, msg="Pessoa não encontrada."))


@router.patch("/{person_id}", response_model=PersonDetail)
def update_person(person_id: uuid.UUID, body: PersonUpdate, session: SessionDep):
    person = get_or_404(session, Person, person_id, msg="Pessoa não encontrada.")
    _not_anonymized(person)
    values = body.model_dump(exclude_unset=True)
    if "cpf" in values:
        digits = values.pop("cpf")
        if digits:
            _cpf_conflict(session, digits, except_id=person.id)
        _set_cpf(person, digits)
    for key in ("full_name",):
        if values.get(key) is None:
            values.pop(key, None)
    apply(person, values)
    session.add(person)
    session.commit()
    session.refresh(person)
    return person_detail(session, person)


@router.get("/{person_id}/cpf", response_model=CpfRead)
def reveal_cpf(person_id: uuid.UUID, session: SessionDep):
    """ "Mostrar": the full CPF, recorded in audit_log (spec §7)."""
    person = get_or_404(session, Person, person_id, msg="Pessoa não encontrada.")
    if not person.cpf_encrypted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Essa pessoa não tem CPF cadastrado.")
    digits = cpf.decrypt(person.cpf_encrypted)
    audit(session, "reveal_cpf", "people", person.id)
    session.commit()
    return CpfRead(cpf=f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}")


def _erase(session: Session, person: Person) -> None:
    try:
        erase_and_record(session, person)
    except ErasureError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Nada foi apagado. {e}") from e


@router.delete("/{person_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_person(person_id: uuid.UUID, session: SessionDep):
    """Only for someone created by mistake, with no adoptions or stays at all
    (deleted ones count). Anyone else: anonymize."""
    person = get_or_404(session, Person, person_id, msg="Pessoa não encontrada.")
    if has_history(session, person.id):
        raise conflict("Essa pessoa tem adoções ou LTs no histórico: use Remover dados (anonimizar).")
    _erase(session, person)


@router.post("/{person_id}/anonymize", response_model=PersonDetail)
def anonymize_person(person_id: uuid.UUID, session: SessionDep):
    """LGPD erasure: real, immediate, not restorable (spec §7)."""
    person = get_or_404(session, Person, person_id, msg="Pessoa não encontrada.")
    if not has_history(session, person.id):
        raise conflict("Sem histórico: exclua a pessoa em vez de anonimizar.")
    _erase(session, person)
    session.refresh(person)
    return person_detail(session, person)
