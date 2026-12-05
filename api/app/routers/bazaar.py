"""Bazar (público, spec §6). Public models only (spec §2)."""

from fastapi import APIRouter
from sqlmodel import col, select

from app.db import SessionDep
from app.models.bazaar import BazaarItem, BazaarItemRead, BazaarStatus
from app.queries import bazaar_item_by_slug, bazaar_item_reads

router = APIRouter(prefix="/api/bazaar", tags=["public"])


@router.get("", response_model=list[BazaarItemRead])
def list_bazaar(session: SessionDep):
    """Newest first. Sold items leave the list at once; their links keep working."""
    rows = session.exec(
        select(BazaarItem)
        .where(BazaarItem.status != BazaarStatus.sold)
        .order_by(col(BazaarItem.created_at).desc())
    )
    return bazaar_item_reads(session, list(rows))


@router.get("/{slug}", response_model=BazaarItemRead)
def get_bazaar_item(slug: str, session: SessionDep):
    return bazaar_item_reads(session, [bazaar_item_by_slug(session, slug)])[0]
