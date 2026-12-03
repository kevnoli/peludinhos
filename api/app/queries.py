"""Building response models that need more than one table. Summaries are
built from public, non-deleted rows only, even for the admin (spec §2)."""

import uuid
from collections import defaultdict

from fastapi import HTTPException, status
from sqlmodel import Session, col, select

from app import cpf
from app.models.adoption import Adoption, AdoptionRead, AdoptionStatus, PersonDetail
from app.models.animal import (
    Animal,
    AnimalAdminRead,
    AnimalListItem,
    AnimalRef,
    LastEntry,
    OpenRequest,
    RelationBrief,
)
from app.models.foster_stay import FosterStay, FosterStayRead
from app.models.fundraiser import (
    Fundraiser,
    FundraiserAdminRead,
    FundraiserAnimal,
    FundraiserRead,
    FundraiserStatus,
)
from app.models.person import ADOPTER_FIELDS, Person, PersonBadge, PersonListItem, PersonRef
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
    items = _animal_items(session, animals, AnimalAdminRead)
    ids = [a.id for a in animals]
    if not ids:
        return items
    adoptions = list(
        session.exec(
            select(Adoption).where(col(Adoption.animal_id).in_(ids), Adoption.status == AdoptionStatus.active)
        )
    )
    stays = list(
        session.exec(
            select(FosterStay).where(col(FosterStay.animal_id).in_(ids), col(FosterStay.ended_at).is_(None))
        )
    )
    people = _person_refs(session, {a.person_id for a in adoptions} | {s.person_id for s in stays})
    by_adoption = {
        a.animal_id: RelationBrief(id=a.id, person=people[a.person_id], since=a.adopted_at) for a in adoptions
    }
    by_stay = {
        s.animal_id: RelationBrief(id=s.id, person=people[s.person_id], since=s.started_at) for s in stays
    }
    for item in items:
        item.active_adoption = by_adoption.get(item.id)
        item.current_stay = by_stay.get(item.id)
    return items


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


# --- people, adoptions, foster stays ------------------------------------------


def _animal_refs(session: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, AnimalRef]:
    if not ids:
        return {}
    return {
        a.id: AnimalRef(id=a.id, slug=a.slug, name=a.name, status=a.status)
        for a in session.exec(select(Animal).where(col(Animal.id).in_(ids)))
    }


def _person_refs(session: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, PersonRef]:
    if not ids:
        return {}
    return {
        p.id: PersonRef(id=p.id, full_name=p.full_name, anonymized=p.anonymized_at is not None)
        for p in session.exec(select(Person).where(col(Person.id).in_(ids)))
    }


def adoption_reads(session: Session, rows: list[Adoption]) -> list[AdoptionRead]:
    animals = _animal_refs(session, {a.animal_id for a in rows})
    people = _person_refs(session, {a.person_id for a in rows})
    return [
        AdoptionRead.model_validate(a, update={"animal": animals[a.animal_id], "person": people[a.person_id]})
        for a in rows
        if a.animal_id in animals
    ]


def stay_reads(session: Session, rows: list[FosterStay]) -> list[FosterStayRead]:
    animals = _animal_refs(session, {s.animal_id for s in rows})
    people = _person_refs(session, {s.person_id for s in rows})
    return [
        FosterStayRead.model_validate(
            s, update={"animal": animals[s.animal_id], "person": people[s.person_id]}
        )
        for s in rows
        if s.animal_id in animals
    ]


def cpf_masked(person: Person) -> str | None:
    return cpf.mask(cpf.decrypt(person.cpf_encrypted)) if person.cpf_encrypted else None


def missing_for_adoption(person: Person) -> list[str]:
    return [f for f in ADOPTER_FIELDS if not (person.cpf_encrypted if f == "cpf" else getattr(person, f))]


def person_list_items(session: Session, people: list[Person]) -> list[PersonListItem]:
    ids = [p.id for p in people]
    badges: dict[uuid.UUID, list[PersonBadge]] = defaultdict(list)
    if ids:
        stays = list(
            session.exec(
                select(FosterStay)
                .where(col(FosterStay.person_id).in_(ids))
                .order_by(col(FosterStay.started_at).desc())
            )
        )
        adoptions = list(
            session.exec(
                select(Adoption)
                .where(col(Adoption.person_id).in_(ids), Adoption.status == AdoptionStatus.active)
                .order_by(col(Adoption.adopted_at).desc())
            )
        )
        animals = _animal_refs(session, {s.animal_id for s in stays} | {a.animal_id for a in adoptions})
        for a in adoptions:
            if (ref := animals.get(a.animal_id)) is not None:
                badges[a.person_id].append(
                    PersonBadge(kind="adopted", animal_id=ref.id, animal_name=ref.name, animal_slug=ref.slug)
                )
        for s in stays:
            if (ref := animals.get(s.animal_id)) is not None:
                kind = "foster_current" if s.ended_at is None else "foster_past"
                badges[s.person_id].append(
                    PersonBadge(kind=kind, animal_id=ref.id, animal_name=ref.name, animal_slug=ref.slug)
                )
    return [
        PersonListItem(
            id=p.id,
            full_name=p.full_name,
            whatsapp=p.whatsapp,
            neighborhood=p.neighborhood,
            cpf_masked=cpf_masked(p),
            anonymized_at=p.anonymized_at,
            badges=sorted(badges.get(p.id, []), key=lambda b: b.kind != "foster_current"),
        )
        for p in people
    ]


def person_detail(session: Session, person: Person) -> PersonDetail:
    adoptions = session.exec(
        select(Adoption).where(Adoption.person_id == person.id).order_by(col(Adoption.adopted_at).desc())
    )
    stays = session.exec(
        select(FosterStay)
        .where(FosterStay.person_id == person.id)
        .order_by(col(FosterStay.ended_at).desc().nulls_first(), col(FosterStay.started_at).desc())
    )
    return PersonDetail.model_validate(
        person,
        update={
            "cpf_masked": cpf_masked(person),
            "missing_for_adoption": missing_for_adoption(person),
            "adoptions": adoption_reads(session, list(adoptions)),
            "foster_stays": stay_reads(session, list(stays)),
        },
    )
