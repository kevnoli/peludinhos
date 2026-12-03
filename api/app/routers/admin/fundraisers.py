"""Vaquinhas e pedidos de ajuda (spec §4)."""

import uuid

from fastapi import Response, status
from sqlmodel import Session, col, select

from app.crud import (
    RESTORE_PARENT_FIRST,
    alive,
    apply,
    conflict,
    get_or_404,
    restore,
    row_values,
    soft_delete,
)
from app.db import SessionDep
from app.models.animal import Animal
from app.models.fundraiser import (
    Fundraiser,
    FundraiserAdminRead,
    FundraiserCreate,
    FundraiserStatus,
    FundraiserUpdate,
)
from app.queries import admin_fundraiser_reads
from app.routers.admin import admin_router
from app.timeutil import utcnow

router = admin_router("/fundraisers")


def _fundraiser_read(session: Session, f: Fundraiser) -> FundraiserAdminRead:
    return admin_fundraiser_reads(session, [f])[0]


def _check_animal(session: Session, animal_id: uuid.UUID | None) -> None:
    if animal_id is not None:
        get_or_404(session, Animal, animal_id, msg="Animal não encontrado.")


@router.get("", response_model=list[FundraiserAdminRead])
def admin_list_fundraisers(session: SessionDep, status: FundraiserStatus | None = None):
    stmt = select(Fundraiser).order_by(col(Fundraiser.created_at).desc())
    if status:
        stmt = stmt.where(Fundraiser.status == status)
    return admin_fundraiser_reads(session, list(session.exec(stmt)))


@router.post("", response_model=FundraiserAdminRead, status_code=status.HTTP_201_CREATED)
def create_fundraiser(body: FundraiserCreate, session: SessionDep):
    _check_animal(session, body.animal_id)
    f = Fundraiser.model_validate(row_values(body))
    session.add(f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


@router.patch("/{fundraiser_id}", response_model=FundraiserAdminRead)
def update_fundraiser(fundraiser_id: uuid.UUID, body: FundraiserUpdate, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id)
    values = row_values(body, exclude_unset=True)
    if "animal_id" in values:
        _check_animal(session, values["animal_id"])
    if "raised_cents" in values:
        values["raised_updated_at"] = utcnow()
    apply(f, values)
    if f.goal_cents is None:
        # No money goal, no progress (spec §4).
        f.raised_cents = None
        f.raised_updated_at = None
    session.add(f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


@router.post("/{fundraiser_id}/close", response_model=FundraiserAdminRead)
def close_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id)
    if f.status != FundraiserStatus.closed:
        f.status = FundraiserStatus.closed
        f.closed_at = utcnow()
        session.add(f)
        session.commit()
        session.refresh(f)
    return _fundraiser_read(session, f)


@router.post("/{fundraiser_id}/reopen", response_model=FundraiserAdminRead)
def reopen_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id)
    if f.status != FundraiserStatus.open:
        f.status = FundraiserStatus.open
        f.closed_at = None
        session.add(f)
        session.commit()
        session.refresh(f)
    return _fundraiser_read(session, f)


@router.delete("/{fundraiser_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    soft_delete(session, get_or_404(session, Fundraiser, fundraiser_id))
    session.commit()


@router.post("/{fundraiser_id}/restore", response_model=FundraiserAdminRead)
def restore_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id, deleted=True)
    if f.animal_id and not alive(session, Animal, f.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    restore(session, f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)
