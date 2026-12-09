"""Arquivos privados, só com sessão (spec §9): termos de adoção e qualquer foto."""

import uuid
from typing import Annotated, Literal

from fastapi import File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from app.crud import unprocessable
from app.db import INCLUDE_DELETED, SessionDep, audit
from app.models.photo import Photo
from app.models.private_file import PrivateFile, PrivateFileKind, PrivateFileRead
from app.photos import PDF_SUFFIX, VARIANTS, BadImage, locate, private_dir
from app.private_files import store_term
from app.routers.admin import admin_router
from app.routers.admin.photos import read_limited

router = admin_router("/files")


def private_file_read(pf: PrivateFile) -> PrivateFileRead:
    return PrivateFileRead(
        id=pf.id, kind=pf.kind, content_type=pf.content_type, size=pf.size, url=f"/api/admin/files/{pf.id}"
    )


@router.post("", response_model=PrivateFileRead, status_code=status.HTTP_201_CREATED)
async def upload_file(
    session: SessionDep,
    file: Annotated[UploadFile, File()],
    kind: Annotated[PrivateFileKind, Form()] = PrivateFileKind.adoption_term,
):
    """A signed adoption term (PDF or photo). It's linked when the adoption is
    saved; one never linked is removed by the nightly job after 24 hours."""
    data = await read_limited(file)
    return await run_in_threadpool(_save_file, session, data, kind)


def _save_file(session: Session, data: bytes, kind: PrivateFileKind) -> PrivateFileRead:
    try:
        name, content_type = store_term(data)
    except BadImage as e:
        raise unprocessable(str(e)) from e
    pf = PrivateFile(
        kind=kind, path=name, content_type=content_type, size=(private_dir() / name).stat().st_size
    )
    session.add(pf)
    session.commit()
    session.refresh(pf)
    return private_file_read(pf)


@router.get("/{file_id}")
def get_file(file_id: uuid.UUID, session: SessionDep, v: Literal["1600", "480", "og"] = "1600"):
    """A private file (opening it is logged), or any photo, public or not,
    deleted ones included (Lixeira previews)."""
    pf = session.get(PrivateFile, file_id)
    if pf is not None:
        audit(session, "open_file", "private_files", pf.id)
        session.commit()
        path = private_dir() / pf.path
        if not path.exists():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
        return FileResponse(path, media_type=pf.content_type)
    photo = session.exec(
        select(Photo).where(Photo.id == file_id).execution_options(**INCLUDE_DELETED)
    ).first()
    if photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
    if photo.is_pdf:
        suffix, media_type = PDF_SUFFIX, "application/pdf"
    else:
        suffix, _, fmt = VARIANTS[v]
        media_type = "image/webp" if fmt == "WEBP" else "image/jpeg"
    found = locate(photo.path, suffix)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
    return FileResponse(found, media_type=media_type)
