"""Configurações: Pix, contato, links."""

from app.crud import apply
from app.db import SessionDep
from app.models.settings import SettingsRead, SettingsUpdate
from app.queries import load_settings
from app.routers.admin import admin_router

router = admin_router("/settings")


@router.put("", response_model=SettingsRead)
def update_settings(body: SettingsUpdate, session: SessionDep):
    row = load_settings(session)
    apply(row, body.model_dump())
    session.add(row)
    session.commit()
    session.refresh(row)
    return row
