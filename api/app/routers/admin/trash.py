"""Lixeira: excluídos nos últimos 30 dias (spec §8)."""

import uuid
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlmodel import col, select

from app.crud import TRASH_DAYS
from app.db import INCLUDE_DELETED, SessionDep
from app.models.adoption import Adoption
from app.models.animal import Animal
from app.models.bazaar import BazaarItem
from app.models.expense import Expense
from app.models.foster_stay import FosterStay
from app.models.fundraiser import Fundraiser
from app.models.photo import Photo
from app.models.timeline import TimelineEntry
from app.routers.admin import admin_router
from app.timeutil import utcnow

router = admin_router("/trash")


class TrashItem(BaseModel):
    entity: Literal["animal", "bazaar", "fundraiser", "photo", "timeline", "expense"]
    id: uuid.UUID
    label: str
    animal_id: uuid.UUID | None
    deleted_at: datetime


@router.get("", response_model=list[TrashItem])
def trash(session: SessionDep):
    """Children deleted with their parent are restored with that parent."""
    since = utcnow() - timedelta(days=TRASH_DAYS)
    q = INCLUDE_DELETED
    deleted_animals = {
        a.id: a.deleted_at
        for a in session.exec(
            select(Animal).where(col(Animal.deleted_at).is_not(None)).execution_options(**q)
        )
    }
    # Adoptions and stays aren't in the Lixeira (spec §8): the entry one took
    # with it stays out too, or restoring it alone would republish "Adotado!".
    with_flow = {
        (r.animal_id, r.deleted_at)
        for model in (Adoption, FosterStay)
        for r in session.exec(select(model).where(col(model.deleted_at) >= since).execution_options(**q))
    }
    items: list[TrashItem] = []

    def add(entity, id_, label, animal_id, deleted_at: datetime | None) -> None:
        if deleted_at is None or deleted_at < since:
            return
        if entity != "expense" and animal_id is not None and deleted_animals.get(animal_id) == deleted_at:
            return  # went with its animal
        items.append(
            TrashItem(entity=entity, id=id_, label=label, animal_id=animal_id, deleted_at=deleted_at)
        )

    for a in session.exec(select(Animal).where(col(Animal.deleted_at).is_not(None)).execution_options(**q)):
        add("animal", a.id, a.name, None, a.deleted_at)

    for b in session.exec(
        select(BazaarItem).where(col(BazaarItem.deleted_at) >= since).execution_options(**q)
    ):
        add("bazaar", b.id, b.name, None, b.deleted_at)

    for f in session.exec(
        select(Fundraiser).where(col(Fundraiser.deleted_at) >= since).execution_options(**q)
    ):
        add("fundraiser", f.id, f.title, f.animal_id, f.deleted_at)

    with_owner = set()
    for e in session.exec(
        select(TimelineEntry).where(col(TimelineEntry.deleted_at) >= since).execution_options(**q)
    ):
        if e.photo_id:
            with_owner.add((e.photo_id, e.deleted_at))
        if (e.animal_id, e.deleted_at) in with_flow:
            continue
        add("timeline", e.id, e.text[:80] or e.type, e.animal_id, e.deleted_at)

    for e in session.exec(select(Expense).where(col(Expense.deleted_at) >= since).execution_options(**q)):
        if e.receipt_photo_id:
            with_owner.add((e.receipt_photo_id, e.deleted_at))
        add("expense", e.id, e.description[:80] or "Gasto", e.animal_id, e.deleted_at)

    deleted_items = {
        b.id: b.deleted_at
        for b in session.exec(
            select(BazaarItem).where(col(BazaarItem.deleted_at).is_not(None)).execution_options(**q)
        )
    }
    for p in session.exec(select(Photo).where(col(Photo.deleted_at) >= since).execution_options(**q)):
        if p.bazaar_item_id is not None and deleted_items.get(p.bazaar_item_id) == p.deleted_at:
            continue  # went with its bazaar item
        if (p.id, p.deleted_at) not in with_owner:
            add("photo", p.id, p.caption or "Foto", p.animal_id, p.deleted_at)

    items.sort(key=lambda i: i.deleted_at, reverse=True)
    return items
