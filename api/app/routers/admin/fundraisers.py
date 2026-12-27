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
from app.models.expense import MAX_AMOUNT_CENTS
from app.models.fundraiser import (
    RAFFLE_TYPES,
    Fundraiser,
    FundraiserAdminRead,
    FundraiserCreate,
    FundraiserStatus,
    FundraiserUpdate,
    Raffle,
    RaffleAdmin,
    RaffleInput,
    RaffleSales,
    RaffleWinner,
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


def _raffle(f: Fundraiser, body: RaffleInput | None, sales: RaffleAdmin | None) -> dict | None:
    """The raffle to store, checked against the request and its sales."""
    if body is None:
        return None
    if f.type not in RAFFLE_TYPES:
        raise unprocessable("Rifa só em pedidos de dinheiro (vaquinha, medicação ou ração).")
    _check_numbers(body, sales.sold_numbers if sales else [])
    if any(p.winning_number is not None for p in body.prizes) and not (sales and sales.sales_closed_at):
        raise conflict(SALES_OPEN)
    return body.stored(sales)


SALES_OPEN = "Encerre as vendas antes do sorteio."


def _raffle_of(f: Fundraiser) -> RaffleAdmin:
    if not f.raffle:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este pedido não tem rifa.")
    return RaffleAdmin.model_validate(f.raffle)


def _save_raffle(session: Session, f: Fundraiser, raffle: RaffleAdmin) -> FundraiserAdminRead:
    f.raffle = raffle.model_dump(mode="json")
    _sync_raised(f)
    session.add(f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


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
    if total > MAX_AMOUNT_CENTS:
        raise unprocessable("O valor total das vendas excede o limite permitido.")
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
    f.raffle = _raffle(f, body.raffle, None)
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
        sales = RaffleAdmin.model_validate(f.raffle) if f.raffle else None
        f.raffle = _raffle(f, body.raffle, sales)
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


@router.put("/{fundraiser_id}/raffle/sales", response_model=FundraiserAdminRead)
def set_raffle_sales(fundraiser_id: uuid.UUID, body: RaffleSales, session: SessionDep):
    """Who bought which numbers (the crossed-out ones on the flyer)."""
    f = get_or_404(session, Fundraiser, fundraiser_id, lock=True)
    raffle = _raffle_of(f)
    owner: dict[int, str] = {}
    for b in body.buyers:
        b.numbers = sorted(set(b.numbers))
        for n in b.numbers:
            if n in owner:
                raise conflict(f"O número {n} está com {owner[n]} e com {b.name}.")
            owner[n] = b.name
    sold = sorted(set(body.numbers) | owner.keys())
    if sold and sold[0] < 1:
        raise unprocessable("Os números começam em 1.")
    # Closed sales are final: names can still be given or fixed, numbers can't
    # be sold or freed (the draw is based on them).
    if raffle.sales_closed_at and set(sold) != set(raffle.sold_numbers):
        raise conflict("As vendas estão encerradas. Reabra as vendas para vender ou liberar números.")
    _check_numbers(raffle, sold)
    raffle.sold_numbers = sold
    raffle.buyers = body.buyers
    return _save_raffle(session, f, raffle)


@router.post("/{fundraiser_id}/raffle/close", response_model=FundraiserAdminRead)
def close_raffle_sales(fundraiser_id: uuid.UUID, session: SessionDep):
    """Encerrar vendas: no more numbers for the public; the draw can start."""
    f = get_or_404(session, Fundraiser, fundraiser_id, lock=True)
    raffle = _raffle_of(f)
    raffle.sales_closed_at = raffle.sales_closed_at or utcnow()
    return _save_raffle(session, f, raffle)


@router.post("/{fundraiser_id}/raffle/reopen", response_model=FundraiserAdminRead)
def reopen_raffle_sales(fundraiser_id: uuid.UUID, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id, lock=True)
    raffle = _raffle_of(f)
    if raffle.drawn:
        raise conflict("O sorteio já começou; desfaça os prêmios sorteados antes de reabrir as vendas.")
    raffle.sales_closed_at = None
    return _save_raffle(session, f, raffle)


@router.put("/{fundraiser_id}/raffle/prizes/{index}/winner", response_model=FundraiserAdminRead)
def set_raffle_winner(fundraiser_id: uuid.UUID, index: int, body: RaffleWinner, session: SessionDep):
    """One prize of the draw: the number that won it, or null to undo."""
    f = get_or_404(session, Fundraiser, fundraiser_id, lock=True)
    raffle = _raffle_of(f)
    if not 0 <= index < len(raffle.prizes):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prêmio não encontrado.")
    n = body.number
    if n is not None:
        if not raffle.sales_closed_at:
            raise conflict(SALES_OPEN)
        if n not in raffle.sold_numbers:
            raise conflict(f"O número {n} não foi vendido.")
        other = next((p for i, p in enumerate(raffle.prizes) if i != index and p.winning_number == n), None)
        if other:
            raise conflict(f"O número {n} já ganhou {other.name}.")
    raffle.prizes[index].winning_number = n
    return _save_raffle(session, f, raffle)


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
