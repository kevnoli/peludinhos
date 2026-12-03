"""Animais (público). Public models only (spec §2)."""

from fastapi import APIRouter
from sqlmodel import col, select

from app.db import SessionDep
from app.models.animal import Animal, AnimalListItem, Species
from app.models.expense import AnimalExpenses
from app.models.timeline import TimelineEntry, TimelineRead
from app.queries import animal_by_slug, animal_expenses, animal_items, timeline_reads

router = APIRouter(prefix="/api/animals", tags=["public"])


@router.get("", response_model=list[AnimalListItem])
def list_animals(session: SessionDep, species: Species | None = None):
    """Every live animal at once; filters, search and order stay in the frontend."""
    stmt = select(Animal).order_by(col(Animal.rescued_at).desc())
    if species:
        stmt = stmt.where(Animal.species == species)
    return animal_items(session, list(session.exec(stmt)))


@router.get("/{slug}", response_model=AnimalListItem)
def get_animal(slug: str, session: SessionDep):
    return animal_items(session, [animal_by_slug(session, slug)])[0]


@router.get("/{slug}/expenses", response_model=AnimalExpenses)
def list_animal_expenses(slug: str, session: SessionDep):
    return animal_expenses(session, animal_by_slug(session, slug))


@router.get("/{slug}/timeline", response_model=list[TimelineRead])
def animal_timeline(slug: str, session: SessionDep):
    animal = animal_by_slug(session, slug)
    entries = session.exec(
        select(TimelineEntry)
        .where(TimelineEntry.animal_id == animal.id, TimelineEntry.is_public)
        .order_by(col(TimelineEntry.occurred_at).desc(), col(TimelineEntry.created_at).desc())
    )
    return timeline_reads(session, list(entries))
