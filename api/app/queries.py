"""Building response models that need more than one table. Summaries are
built from public, non-deleted rows only, even for the admin (spec §2)."""

import uuid
from collections import defaultdict

from fastapi import HTTPException, status
from sqlmodel import Session, col, select

from app.models.animal import Animal, AnimalAdminRead, AnimalListItem, LastEntry, OpenRequest
from app.models.fundraiser import (
    Fundraiser,
    FundraiserAdminRead,
    FundraiserAnimal,
    FundraiserRead,
    FundraiserStatus,
)
from app.models.photo import Photo, PhotoOwnerKind
from app.models.settings import AppSettings
from app.models.timeline import TimelineEntry, TimelineRead
from app.photos import photo_admin_read, photo_read, should_be_public


def gallery(session: Session, animal_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Photo]]:
    rows = session.exec(
        select(Photo)
        .where(col(Photo.animal_id).in_(animal_ids), Photo.owner_kind == PhotoOwnerKind.animal)
        .order_by(col(Photo.position).asc().nulls_last(), col(Photo.created_at))
    )
    out: dict[uuid.UUID, list[Photo]] = defaultdict(list)
    for p in rows:
        if p.animal_id is not None and should_be_public(p):
            out[p.animal_id].append(p)
    return out


def animal_items(session: Session, animals: list[Animal]) -> list[AnimalListItem]:
    return _animal_items(session, animals, AnimalListItem)


def admin_animal_items(session: Session, animals: list[Animal]) -> list[AnimalAdminRead]:
    return _animal_items(session, animals, AnimalAdminRead)


def _animal_items[M: AnimalListItem](session: Session, animals: list[Animal], model: type[M]) -> list[M]:
    ids = [a.id for a in animals]
    if not ids:
        return []
    photos = gallery(session, ids)

    requests: dict[uuid.UUID, list[OpenRequest]] = defaultdict(list)
    for f in session.exec(
        select(Fundraiser)
        .where(col(Fundraiser.animal_id).in_(ids), Fundraiser.status == FundraiserStatus.open)
        .order_by(col(Fundraiser.created_at))
    ):
        if f.animal_id is not None:
            requests[f.animal_id].append(OpenRequest(type=f.type, title=f.title))

    last: dict[uuid.UUID, LastEntry] = {}
    for e in session.exec(
        select(TimelineEntry)
        .where(col(TimelineEntry.animal_id).in_(ids), TimelineEntry.is_public)
        .distinct(col(TimelineEntry.animal_id))
        .order_by(
            col(TimelineEntry.animal_id),
            col(TimelineEntry.occurred_at).desc(),
            col(TimelineEntry.created_at).desc(),
        )
    ):
        last[e.animal_id] = LastEntry(type=e.type, occurred_at=e.occurred_at)

    items = []
    for a in animals:
        gallery_photos = [photo_read(p) for p in photos.get(a.id, [])]
        cover = next((p for p in gallery_photos if p.is_cover), gallery_photos[0] if gallery_photos else None)
        items.append(
            model.model_validate(
                a,
                update={
                    "photos": gallery_photos,
                    "cover": cover,
                    "open_requests": requests.get(a.id, []),
                    "last_entry": last.get(a.id),
                },
            )
        )
    return items


def timeline_reads(
    session: Session, entries: list[TimelineEntry], *, admin: bool = False
) -> list[TimelineRead]:
    photo_ids = [e.photo_id for e in entries if e.photo_id]
    photos = (
        {p.id: p for p in session.exec(select(Photo).where(col(Photo.id).in_(photo_ids)))}
        if photo_ids
        else {}
    )
    out = []
    for e in entries:
        photo = photos.get(e.photo_id) if e.photo_id else None
        if photo is not None and not admin and not should_be_public(photo):
            photo = None
        read = (photo_admin_read(photo) if admin else photo_read(photo)) if photo else None
        out.append(TimelineRead.model_validate(e, update={"photo": read}))
    return out


def fundraiser_reads(session: Session, rows: list[Fundraiser]) -> list[FundraiserRead]:
    return _fundraiser_reads(session, rows, FundraiserRead)


def admin_fundraiser_reads(session: Session, rows: list[Fundraiser]) -> list[FundraiserAdminRead]:
    return _fundraiser_reads(session, rows, FundraiserAdminRead)


def _fundraiser_reads[M: FundraiserRead](session: Session, rows: list[Fundraiser], model: type[M]) -> list[M]:
    animal_ids = {f.animal_id for f in rows if f.animal_id}
    animals = (
        {a.id: a for a in session.exec(select(Animal).where(col(Animal.id).in_(animal_ids)))}
        if animal_ids
        else {}
    )
    out = []
    for f in rows:
        a = animals.get(f.animal_id) if f.animal_id else None
        out.append(
            model.model_validate(
                f,
                update={
                    "animal": FundraiserAnimal(id=a.id, slug=a.slug, name=a.name) if a else None,
                    "missing_cents": f.missing_cents,
                },
            )
        )
    return out


def animal_by_slug(session: Session, slug: str) -> Animal:
    animal = session.exec(select(Animal).where(Animal.slug == slug)).first()
    if animal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Animal não encontrado.")
    return animal


def load_settings(session: Session) -> AppSettings:
    row = session.get(AppSettings, 1)
    if row is None:
        row = AppSettings(id=1)
        session.add(row)
        session.commit()
        session.refresh(row)
    return row
