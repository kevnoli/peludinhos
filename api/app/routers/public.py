"""Public endpoints: no login, public models only (spec §2, §9)."""

from fastapi import APIRouter, HTTPException, status
from sqlmodel import Session, col, select

from app.db import SessionDep
from app.models.animal import Animal, AnimalListItem, Species
from app.models.fundraiser import Fundraiser, FundraiserRead, FundraiserStatus
from app.models.settings import AppSettings, SettingsRead
from app.models.timeline import TimelineEntry, TimelineRead
from app.queries import animal_items, fundraiser_reads, timeline_reads

router = APIRouter(prefix="/api", tags=["public"])


def animal_by_slug(session: Session, slug: str) -> Animal:
    animal = session.exec(select(Animal).where(Animal.slug == slug)).first()
    if animal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Animal não encontrado.")
    return animal


@router.get("/animals", response_model=list[AnimalListItem])
def list_animals(session: SessionDep, species: Species | None = None):
    """Every live animal at once; filters, search and order stay in the frontend."""
    stmt = select(Animal).order_by(col(Animal.rescued_at).desc())
    if species:
        stmt = stmt.where(Animal.species == species)
    return animal_items(session, list(session.exec(stmt)))


@router.get("/animals/{slug}", response_model=AnimalListItem)
def get_animal(slug: str, session: SessionDep):
    return animal_items(session, [animal_by_slug(session, slug)])[0]


@router.get("/animals/{slug}/timeline", response_model=list[TimelineRead])
def animal_timeline(slug: str, session: SessionDep):
    animal = animal_by_slug(session, slug)
    entries = session.exec(
        select(TimelineEntry)
        .where(TimelineEntry.animal_id == animal.id, TimelineEntry.is_public)
        .order_by(col(TimelineEntry.occurred_at).desc(), col(TimelineEntry.created_at).desc())
    )
    return timeline_reads(session, list(entries))


@router.get("/fundraisers", response_model=list[FundraiserRead])
def list_fundraisers(session: SessionDep, status: FundraiserStatus | None = None, animal: str | None = None):
    stmt = select(Fundraiser).order_by(col(Fundraiser.created_at).desc())
    if status:
        stmt = stmt.where(Fundraiser.status == status)
    if animal:
        stmt = stmt.where(Fundraiser.animal_id == animal_by_slug(session, animal).id)
    return fundraiser_reads(session, list(session.exec(stmt)))


def load_settings(session: Session) -> AppSettings:
    row = session.get(AppSettings, 1)
    if row is None:
        row = AppSettings(id=1)
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


@router.get("/settings/public", response_model=SettingsRead)
def public_settings(session: SessionDep):
    return load_settings(session)
