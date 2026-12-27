"""Small helpers shared by the routers: date fields, 404s, PATCH, soft delete."""

import re
import unicodedata
import uuid
from collections.abc import Iterable
from datetime import date, datetime
from typing import Protocol

from fastapi import HTTPException, status
from sqlmodel import Session, SQLModel, col, select

from app.db import INCLUDE_DELETED
from app.models.mixins import SoftDeleteMixin
from app.timeutil import day_at_noon, utcnow

RESTORE_PARENT_FIRST = "Restaure o animal primeiro."
TRASH_DAYS = 30


class HasId(Protocol):
    id: uuid.UUID


def row_values(body: SQLModel, *, exclude_unset: bool = False, exclude: set[str] | None = None) -> dict:
    """Dump a Create/Update model for a table: day-only fields become 12:00
    America/Bahia timestamps (spec §8)."""
    values = body.model_dump(exclude_unset=exclude_unset, exclude=exclude)
    return {k: day_at_noon(v) if type(v) is date else v for k, v in values.items()}


def apply(obj: SQLModel, values: dict) -> None:
    for key, value in values.items():
        if value is None and not getattr(type(obj), key).property.columns[0].nullable:
            raise unprocessable(f"O campo {key} não pode ser nulo.")
        setattr(obj, key, value)


def get_or_404[T: HasId](
    session: Session,
    model: type[T],
    id_: uuid.UUID,
    *,
    deleted: bool = False,
    lock: bool = False,
    msg: str = "Não encontrado.",
) -> T:
    stmt = select(model).where(col(model.id) == id_)
    if lock:
        stmt = stmt.with_for_update()
    if deleted:
        stmt = stmt.execution_options(**INCLUDE_DELETED)
    obj = session.exec(stmt).first()
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, msg)
    return obj


def alive(session: Session, model, id_: uuid.UUID) -> bool:
    """Exists and isn't soft-deleted. (Session.get may answer from the
    identity map without the soft-delete filter, so use a query.)"""
    return session.exec(select(model.id).where(model.id == id_)).first() is not None


def conflict(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, msg)


def unprocessable(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, msg)


def soft_delete(session: Session, obj: SoftDeleteMixin, children: Iterable[SoftDeleteMixin] = ()) -> datetime:
    """Stamp the row and its live children with the same deleted_at, so a
    restore brings back exactly what went with it (spec §8)."""
    now = utcnow()
    user_id = session.info.get("user_id")
    for row in (obj, *children):
        if row.deleted_at is None:
            row.deleted_at = now
            row.deleted_by = user_id
            session.add(row)
    return now


def restore(session: Session, obj: SoftDeleteMixin, children: Iterable[SoftDeleteMixin] = ()) -> None:
    stamp = obj.deleted_at
    if stamp is None:
        return
    for row in (obj, *children):
        if row.deleted_at == stamp:
            row.deleted_at = None
            row.deleted_by = None
            session.add(row)


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "animal"


def unique_slug(session: Session, model, base: str) -> str:
    taken = set(
        session.exec(
            select(model.slug).where(col(model.slug).startswith(base)).execution_options(**INCLUDE_DELETED)
        )
    )
    slug = base
    n = 2
    while slug in taken:
        slug = f"{base}-{n}"
        n += 1
    return slug
