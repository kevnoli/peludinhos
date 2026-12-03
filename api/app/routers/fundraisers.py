"""Vaquinhas e pedidos (público). Public models only (spec §2)."""

from fastapi import APIRouter
from sqlmodel import col, select

from app.db import SessionDep
from app.models.fundraiser import Fundraiser, FundraiserRead, FundraiserStatus
from app.queries import animal_by_slug, fundraiser_reads

router = APIRouter(prefix="/api/fundraisers", tags=["public"])


@router.get("", response_model=list[FundraiserRead])
def list_fundraisers(session: SessionDep, status: FundraiserStatus | None = None, animal: str | None = None):
    stmt = select(Fundraiser).order_by(col(Fundraiser.created_at).desc())
    if status:
        stmt = stmt.where(Fundraiser.status == status)
    if animal:
        stmt = stmt.where(Fundraiser.animal_id == animal_by_slug(session, animal).id)
    return fundraiser_reads(session, list(session.exec(stmt)))
