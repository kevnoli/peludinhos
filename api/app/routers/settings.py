"""Configurações públicas (Pix, contato). Public models only (spec §2)."""

from fastapi import APIRouter

from app.db import SessionDep
from app.models.settings import SettingsRead
from app.queries import load_settings

router = APIRouter(prefix="/api/settings", tags=["public"])


@router.get("/public", response_model=SettingsRead)
def public_settings(session: SessionDep):
    return load_settings(session)
