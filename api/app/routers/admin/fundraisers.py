"""Vaquinhas e pedidos de ajuda (spec §4)."""

import uuid

from fastapi import HTTPException, Response, status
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
    unprocessable,
)
from app.db import SessionDep
from app.models.animal import Animal
from app.models.fundraiser import (
    RAFFLE_TYPES,
    Fundraiser,
    FundraiserAdminRead,
    FundraiserCreate,
    FundraiserStatus,
    FundraiserUpdate,
    Raffle,
    RaffleInput,
    RaffleSold,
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


def _raffle(f: Fundraiser, body: RaffleInput | None, sold: list[int]) -> dict | None:
    """The raffle to store, checked against the request and its sold numbers."""
    if body is None:
        return None
    if f.type not in RAFFLE_TYPES:
        raise unprocessable("Rifa só em pedidos de dinheiro (vaquinha, medicação ou ração).")
    _check_numbers(body, sold)
    return body.stored(sold)


def _check_numbers(raffle: RaffleInput | Raffle, sold: list[int]) -> None:
    """Sold numbers exist in the raffle, and every winner was sold."""
    over = [n for n in sold if n > raffle.number_count]
    if over:
        raise conflict(f"O número {over[0]} já foi vendido e não cabe em {raffle.number_count} números.")
    taken = set(sold)
    for p in raffle.prizes:
        if p.winning_number is not None and p.winning_number not in taken:
            raise conflict(f"O número {p.winning_number} não foi vendido; marque-o como vendido antes.")


def _sync_raised(f: Fundraiser) -> None:
    """With a raffle, the amount raised is what its sold numbers add up to,
    never typed by hand (spec §4)."""
    if not f.raffle:
        return
    r = Raffle.model_validate(f.raffle)
    total = len(r.sold_numbers) * r.price_cents
    if f.raised_cents != total:
        f.raised_cents = total
        f.raised_updated_at = utcnow()


@router.get("", response_model=list[FundraiserAdminRead])
def admin_list_fundraisers(session: SessionDep, status: FundraiserStatus | None = None):
    stmt = select(Fundraiser).order_by(col(Fundraiser.created_at).desc())
    if status:
        stmt = stmt.where(Fundraiser.status == status)
    return admin_fundraiser_reads(session, list(session.exec(stmt)))


@router.post("", response_model=FundraiserAdminRead, status_code=status.HTTP_201_CREATED)
def create_fundraiser(body: FundraiserCreate, session: SessionDep):
    _check_animal(session, body.animal_id)
    f = Fundraiser.model_validate(row_values(body, exclude={"raffle"}))
    f.raffle = _raffle(f, body.raffle, [])
    _sync_raised(f)
    session.add(f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


@router.patch("/{fundraiser_id}", response_model=FundraiserAdminRead)
def update_fundraiser(fundraiser_id: uuid.UUID, body: FundraiserUpdate, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id, lock=True)
    values = row_values(body, exclude_unset=True, exclude={"raffle"})
    if "animal_id" in values:
        _check_animal(session, values["animal_id"])
    if f.raffle and not ("raffle" in body.model_fields_set and body.raffle is None):
        values.pop("raised_cents", None)  # comes from the raffle
    if "raised_cents" in values:
        values["raised_updated_at"] = utcnow()
    apply(f, values)
    if "raffle" in body.model_fields_set:
        # Editing keeps the numbers already sold; null removes the raffle.
        sold = Raffle.model_validate(f.raffle).sold_numbers if f.raffle else []
        f.raffle = _raffle(f, body.raffle, sold)
    elif f.raffle and f.type not in RAFFLE_TYPES:
        raise unprocessable("Rifa só em pedidos de dinheiro (vaquinha, medicação ou ração).")
    _sync_raised(f)
    if f.goal_cents is None and not f.raffle:
        # No money goal, no progress (spec §4).
        f.raised_cents = None
        f.raised_updated_at = None
    session.add(f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


@router.put("/{fundraiser_id}/raffle/sold", response_model=FundraiserAdminRead)
def set_raffle_sold(fundraiser_id: uuid.UUID, body: RaffleSold, session: SessionDep):
    """Marks which numbers were sold (the crossed-out ones on the flyer)."""
    f = get_or_404(session, Fundraiser, fundraiser_id, lock=True)
    if not f.raffle:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este pedido não tem rifa.")
    raffle = Raffle.model_validate(f.raffle)
    sold = sorted(set(body.numbers))
    if sold and sold[0] < 1:
        raise unprocessable("Os números começam em 1.")
    _check_numbers(raffle, sold)
    raffle.sold_numbers = sold
    f.raffle = raffle.model_dump(mode="json")
    _sync_raised(f)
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
