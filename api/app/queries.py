"""Building response models that need more than one table. Summaries are
built from public, non-deleted rows only, even for the admin (spec §2)."""

import uuid
from collections import defaultdict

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
from app.models.timeline import TimelineEntry, TimelineRead
from app.photos import photo_admin_read, photo_read, should_be_public


def gallery(session: Session, animal_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Photo]]:
    rows = session.exec(
        select(Photo)
        .where(col(Photo.animal_id).in_(animal_ids), Photo.owner_kind == PhotoOwnerKind.animal)
        .order_by(col(Photo.position).asc().nulls_last(), Photo.created_at)
    )
    out: dict[uuid.UUID, list[Photo]] = defaultdict(list)
    for p in rows:
        if should_be_public(p):
            out[p.animal_id].append(p)
    return out


def animal_items(session: Session, animals: list[Animal], *, admin: bool = False) -> list[AnimalListItem]:
    ids = [a.id for a in animals]
    if not ids:
        return []
    photos = gallery(session, ids)

    requests: dict[uuid.UUID, list[OpenRequest]] = defaultdict(list)
    for f in session.exec(
        select(Fundraiser)
        .where(col(Fundraiser.animal_id).in_(ids), Fundraiser.status == FundraiserStatus.open)
        .order_by(Fundraiser.created_at)
    ):
        requests[f.animal_id].append(OpenRequest(type=f.type, title=f.title))

    last: dict[uuid.UUID, LastEntry] = {}
    for e in session.exec(
        select(TimelineEntry)
        .where(col(TimelineEntry.animal_id).in_(ids), TimelineEntry.is_public)
        .distinct(TimelineEntry.animal_id)
        .order_by(
            TimelineEntry.animal_id,
            col(TimelineEntry.occurred_at).desc(),
            col(TimelineEntry.created_at).desc(),
        )
    ):
        last[e.animal_id] = LastEntry(type=e.type, occurred_at=e.occurred_at)

    model = AnimalAdminRead if admin else AnimalListItem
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


def fundraiser_reads(
    session: Session, rows: list[Fundraiser], *, admin: bool = False
) -> list[FundraiserRead]:
    animal_ids = {f.animal_id for f in rows if f.animal_id}
    animals = (
        {a.id: a for a in session.exec(select(Animal).where(col(Animal.id).in_(animal_ids)))}
        if animal_ids
        else {}
    )
    model = FundraiserAdminRead if admin else FundraiserRead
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
