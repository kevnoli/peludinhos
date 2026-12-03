"""Lançamentos da prestação de contas (spec §4, §8)."""

import uuid

from fastapi import Response, status
from sqlmodel import Session, col, select

from app.crud import apply, conflict, get_or_404, restore, row_values, soft_delete, unprocessable
from app.db import INCLUDE_DELETED, SessionDep
from app.models.animal import Animal
from app.models.expense import Expense, ExpenseAdminRead, ExpenseCreate, ExpenseUpdate
from app.models.fundraiser import Fundraiser
from app.models.photo import Photo, PhotoOwnerKind
from app.queries import EXPENSE_ORDER, admin_expense_reads
from app.routers.admin import admin_router

router = admin_router("/expenses")
RECEIPT_FIELDS = {"receipt_photo_id", "receipt_public"}


def _check_links(session: Session, values: dict) -> None:
    if values.get("animal_id") is not None:
        get_or_404(session, Animal, values["animal_id"], msg="Animal não encontrado.")
    if values.get("fundraiser_id") is not None:
        get_or_404(session, Fundraiser, values["fundraiser_id"], msg="Pedido de ajuda não encontrado.")


def _receipt_photos(session: Session, *ids: uuid.UUID | None) -> dict[uuid.UUID, Photo]:
    photo_ids = {id_ for id_ in ids if id_ is not None}
    if not photo_ids:
        return {}
    stmt = (
        select(Photo)
        .where(col(Photo.id).in_(photo_ids))
        .order_by(col(Photo.id))
        .with_for_update()
        .execution_options(**INCLUDE_DELETED)
    )
    return {photo.id: photo for photo in session.exec(stmt)}


def _set_receipt(session: Session, expense: Expense, values: dict) -> None:
    old_id = expense.receipt_photo_id
    new_id = values.get("receipt_photo_id", old_id)
    replacing = new_id != old_id
    # A replacement starts private unless the form expressly publishes it.
    public = bool(new_id and values.get("receipt_public", expense.receipt_public and not replacing))
    photos = _receipt_photos(session, old_id, new_id)
    photo = photos.get(new_id) if new_id is not None else None
    if new_id is not None and replacing:
        if photo is None or photo.deleted_at is not None or photo.owner_kind != PhotoOwnerKind.receipt:
            raise unprocessable("Selecione uma foto de recibo disponível.")
        attached = session.exec(
            select(Expense.id).where(Expense.receipt_photo_id == new_id).execution_options(**INCLUDE_DELETED)
        ).first()
        if attached is not None:
            raise conflict("Essa foto já está em outro gasto.")

    old = photos.get(old_id) if old_id is not None else None
    if replacing and old is not None:
        old.is_public = False
        soft_delete(session, old)
    if photo is not None:
        photo.is_public = public
    expense.receipt_photo_id = new_id
    expense.receipt_public = public


def _expense(session: Session, expense_id: uuid.UUID, *, deleted: bool = False) -> Expense:
    return get_or_404(session, Expense, expense_id, lock=True, deleted=deleted, msg="Gasto não encontrado.")


@router.get("", response_model=list[ExpenseAdminRead])
def list_expenses(session: SessionDep):
    rows = list(session.exec(select(Expense).order_by(*EXPENSE_ORDER)))
    return admin_expense_reads(session, rows)


@router.get("/{expense_id}", response_model=ExpenseAdminRead)
def get_expense(expense_id: uuid.UUID, session: SessionDep):
    expense = get_or_404(session, Expense, expense_id, msg="Gasto não encontrado.")
    return admin_expense_reads(session, [expense])[0]


@router.post("", response_model=ExpenseAdminRead, status_code=status.HTTP_201_CREATED)
def create_expense(body: ExpenseCreate, session: SessionDep):
    values = row_values(body, exclude=RECEIPT_FIELDS)
    _check_links(session, values)
    expense = Expense.model_validate(values)
    _set_receipt(session, expense, body.model_dump(include=RECEIPT_FIELDS))
    session.add(expense)
    session.commit()
    return admin_expense_reads(session, [expense])[0]


@router.patch("/{expense_id}", response_model=ExpenseAdminRead)
def update_expense(expense_id: uuid.UUID, body: ExpenseUpdate, session: SessionDep):
    expense = _expense(session, expense_id)
    values = row_values(body, exclude_unset=True, exclude=RECEIPT_FIELDS)
    _check_links(session, values)
    receipt = body.model_dump(exclude_unset=True, include=RECEIPT_FIELDS)
    if receipt:
        _set_receipt(session, expense, receipt)
    apply(expense, values)
    session.commit()
    return admin_expense_reads(session, [expense])[0]


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_expense(expense_id: uuid.UUID, session: SessionDep):
    expense = _expense(session, expense_id)
    soft_delete(session, expense, _receipt_photos(session, expense.receipt_photo_id).values())
    session.commit()


@router.post("/{expense_id}/restore", response_model=ExpenseAdminRead)
def restore_expense(expense_id: uuid.UUID, session: SessionDep):
    expense = _expense(session, expense_id, deleted=True)
    restore(session, expense, _receipt_photos(session, expense.receipt_photo_id).values())
    session.commit()
    return admin_expense_reads(session, [expense])[0]
