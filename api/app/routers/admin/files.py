"""Arquivos privados, só com sessão (spec §9)."""

import uuid
from typing import Literal

from fastapi import HTTPException, status
from fastapi.responses import FileResponse

from app.crud import get_or_404
from app.db import SessionDep
from app.models.photo import Photo
from app.photos import VARIANTS, locate
from app.routers.admin import admin_router

router = admin_router("/files")


@router.get("/{file_id}")
def get_file(file_id: uuid.UUID, session: SessionDep, v: Literal["1600", "480", "og"] = "1600"):
    """Any photo, public or not, deleted ones included (Lixeira previews).
    Private adoption terms join here in phase 2."""
    photo = get_or_404(session, Photo, file_id, deleted=True, msg="Arquivo não encontrado.")
    suffix, _, fmt = VARIANTS[v]
    found = locate(photo.path, suffix)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
    return FileResponse(found, media_type="image/webp" if fmt == "WEBP" else "image/jpeg")
