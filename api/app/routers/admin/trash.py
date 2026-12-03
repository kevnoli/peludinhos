"""Lixeira: excluídos nos últimos 30 dias (spec §8)."""

import uuid
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlmodel import col, select

from app.db import INCLUDE_DELETED, SessionDep
from app.models.animal import Animal
from app.models.photo import Photo
from app.models.timeline import TimelineEntry
from app.routers.admin import admin_router
from app.timeutil import utcnow

router = admin_router("/trash")


TRASH_DAYS = 30


class TrashItem(BaseModel):
    entity: Literal["animal", "photo", "timeline"]
    id: uuid.UUID
    label: str
    animal_id: uuid.UUID | None
    deleted_at: datetime


@router.get("", response_model=list[TrashItem])
def trash(session: SessionDep):
    """Deleted in the last 30 days: animals, photos and timeline entries
    (expenses join in phase 3; anything else is restored with the CLI).
    Children deleted together with their animal (or a photo with its entry)
    aren't listed on their own: restoring the parent brings them back."""
    since = utcnow() - timedelta(days=TRASH_DAYS)
    q = INCLUDE_DELETED
    deleted_animals = {
        a.id: a.deleted_at
        for a in session.exec(
            select(Animal).where(col(Animal.deleted_at).is_not(None)).execution_options(**q)
        )
    }
    items: list[TrashItem] = []

    def add(entity, id_, label, animal_id, deleted_at: datetime | None) -> None:
        if deleted_at is None or deleted_at < since:
            return
        if animal_id is not None and deleted_animals.get(animal_id) == deleted_at:
            return  # went with its animal
        items.append(
            TrashItem(entity=entity, id=id_, label=label, animal_id=animal_id, deleted_at=deleted_at)
        )

    for a in session.exec(select(Animal).where(col(Animal.deleted_at).is_not(None)).execution_options(**q)):
        add("animal", a.id, a.name, None, a.deleted_at)

    with_entry = set()
    for e in session.exec(
        select(TimelineEntry).where(col(TimelineEntry.deleted_at) >= since).execution_options(**q)
    ):
        if e.photo_id:
            with_entry.add((e.photo_id, e.deleted_at))
        add("timeline", e.id, e.text[:80] or e.type, e.animal_id, e.deleted_at)

    for p in session.exec(select(Photo).where(col(Photo.deleted_at) >= since).execution_options(**q)):
        if (p.id, p.deleted_at) not in with_entry:
            add("photo", p.id, p.caption or "Foto", p.animal_id, p.deleted_at)

    items.sort(key=lambda i: i.deleted_at, reverse=True)
    return items
