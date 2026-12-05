"""Bazar (admin, spec §6). Marking an item sold records no value: no income in the app."""

import uuid

from fastapi import Response, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.crud import apply, conflict, get_or_404, restore, slugify, soft_delete
from app.db import INCLUDE_DELETED, SessionDep
from app.models.bazaar import BazaarItem, BazaarItemCreate, BazaarItemRead, BazaarItemUpdate, BazaarStatus
from app.models.photo import Photo
from app.queries import bazaar_item_reads
from app.routers.admin import admin_router
from app.timeutil import utcnow

router = admin_router("/bazaar")

NOT_FOUND = "Item não encontrado."


def _read(session: Session, item: BazaarItem) -> BazaarItemRead:
    return bazaar_item_reads(session, [item])[0]


def _photos(session: Session, item: BazaarItem) -> list[Photo]:
    return list(
        session.exec(
            select(Photo).where(Photo.bazaar_item_id == item.id).execution_options(**INCLUDE_DELETED)
        )
    )


def _unique_slug(session: Session, name: str) -> str:
    base = slugify(name)[:90]
    if base == "animal":  # slugify's fallback for names with no letters
        base = "item"
    taken = set(
        session.exec(
            select(BazaarItem.slug)
            .where(col(BazaarItem.slug).startswith(base))
            .execution_options(**INCLUDE_DELETED)
        )
    )
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def _set_status(item: BazaarItem, new: BazaarStatus) -> None:
    if new == item.status:
        return
    item.status = new
    item.sold_at = utcnow() if new == BazaarStatus.sold else None


@router.get("", response_model=list[BazaarItemRead])
def admin_list_bazaar(session: SessionDep):
    """Every live item, sold ones included."""
    rows = session.exec(select(BazaarItem).order_by(col(BazaarItem.created_at).desc()))
    return bazaar_item_reads(session, list(rows))


@router.get("/{item_id}", response_model=BazaarItemRead)
def admin_get_bazaar_item(item_id: uuid.UUID, session: SessionDep):
    return _read(session, get_or_404(session, BazaarItem, item_id, msg=NOT_FOUND))


@router.post("", response_model=BazaarItemRead, status_code=status.HTTP_201_CREATED)
def create_bazaar_item(body: BazaarItemCreate, session: SessionDep):
    item = BazaarItem.model_validate(
        body.model_dump(exclude={"status"}), update={"slug": _unique_slug(session, body.name)}
    )
    _set_status(item, body.status)
    session.add(item)
    try:
        session.commit()
    except IntegrityError as e:  # a concurrent create took the slug
        session.rollback()
        raise conflict("Tente de novo: outro item acabou de ser criado com esse nome.") from e
    session.refresh(item)
    return _read(session, item)


@router.patch("/{item_id}", response_model=BazaarItemRead)
def update_bazaar_item(item_id: uuid.UUID, body: BazaarItemUpdate, session: SessionDep):
    """Also the one-tap status change from the list. The slug never changes,
    so links already shared keep working after a rename."""
    item = get_or_404(session, BazaarItem, item_id, lock=True, msg=NOT_FOUND)
    values = body.model_dump(exclude_unset=True)
    new_status = values.pop("status", None)
    for key in ("name", "description", "details"):
        if key in values and values[key] is None:
            values.pop(key)
    apply(item, values)
    if new_status is not None:
        _set_status(item, new_status)
    session.add(item)
    session.commit()
    session.refresh(item)
    return _read(session, item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_bazaar_item(item_id: uuid.UUID, session: SessionDep):
    item = get_or_404(session, BazaarItem, item_id, lock=True, msg=NOT_FOUND)
    soft_delete(session, item, _photos(session, item))
    session.commit()


@router.post("/{item_id}/restore", response_model=BazaarItemRead)
def restore_bazaar_item(item_id: uuid.UUID, session: SessionDep):
    item = get_or_404(session, BazaarItem, item_id, deleted=True, lock=True, msg=NOT_FOUND)
    if item.purged_at is not None:
        raise conflict("O prazo da Lixeira terminou para este item.")
    restore(session, item, _photos(session, item))
    session.commit()
    session.refresh(item)
    return _read(session, item)
