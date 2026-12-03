"""Admin endpoints (session + role admin; X-Requested-With on writes)."""

import uuid
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.auth import require_role
from app.config import config
from app.crud import (
    alive,
    apply,
    conflict,
    get_or_404,
    restore,
    row_values,
    slugify,
    soft_delete,
    unprocessable,
)
from app.db import INCLUDE_DELETED, SessionDep
from app.models.animal import (
    FLOW_STATUSES,
    Animal,
    AnimalAdminRead,
    AnimalCreate,
    AnimalStatus,
    AnimalUpdate,
    check_species_fields,
)
from app.models.fundraiser import (
    Fundraiser,
    FundraiserAdminRead,
    FundraiserCreate,
    FundraiserStatus,
    FundraiserUpdate,
)
from app.models.photo import Photo, PhotoAdminRead, PhotoOwnerKind, PhotoUpdate
from app.models.settings import SettingsRead, SettingsUpdate
from app.models.timeline import TimelineCreate, TimelineEntry, TimelineRead, TimelineUpdate
from app.models.user import Role
from app.photos import VARIANTS, BadImage, locate, photo_admin_read, process_upload
from app.queries import animal_items, fundraiser_reads, timeline_reads
from app.routers.public import load_settings
from app.timeutil import utcnow

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_role(Role.admin))])

NO_CONTENT = {"status_code": status.HTTP_204_NO_CONTENT, "response_class": Response}
RESTORE_PARENT_FIRST = "Restaure o animal primeiro."


# --- animals ----------------------------------------------------------------


def _animal_children(session: Session, animal: Animal) -> list:
    q = {"execution_options": INCLUDE_DELETED}
    return [
        *session.exec(select(Photo).where(Photo.animal_id == animal.id), **q),
        *session.exec(select(TimelineEntry).where(TimelineEntry.animal_id == animal.id), **q),
        *session.exec(select(Fundraiser).where(Fundraiser.animal_id == animal.id), **q),
    ]


def _admin_animal(session: Session, animal: Animal) -> AnimalAdminRead:
    return animal_items(session, [animal], admin=True)[0]


def _unique_slug(session: Session, name: str) -> str:
    base = slugify(name)[:70]
    taken = set(
        session.exec(
            select(Animal.slug).where(col(Animal.slug).startswith(base)).execution_options(**INCLUDE_DELETED)
        )
    )
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


@router.get("/animals", response_model=list[AnimalAdminRead])
def admin_list_animals(session: SessionDep):
    animals = list(session.exec(select(Animal).order_by(col(Animal.rescued_at).desc())))
    return animal_items(session, animals, admin=True)


@router.get("/animals/{animal_id}", response_model=AnimalAdminRead)
def admin_get_animal(animal_id: uuid.UUID, session: SessionDep):
    return _admin_animal(session, get_or_404(session, Animal, animal_id))


@router.post("/animals", response_model=AnimalAdminRead, status_code=status.HTTP_201_CREATED)
def create_animal(body: AnimalCreate, session: SessionDep):
    animal = Animal.model_validate(row_values(body), update={"slug": _unique_slug(session, body.name)})
    animal.traits = body.traits.model_dump()
    session.add(animal)
    try:
        session.commit()
    except IntegrityError as e:  # a concurrent create took the slug
        session.rollback()
        raise conflict("Tente de novo: outro animal acabou de ser criado com esse nome.") from e
    session.refresh(animal)
    return _admin_animal(session, animal)


@router.patch("/animals/{animal_id}", response_model=AnimalAdminRead)
def update_animal(animal_id: uuid.UUID, body: AnimalUpdate, session: SessionDep):
    animal = get_or_404(session, Animal, animal_id, lock=True)
    values = row_values(body, exclude_unset=True)
    if "traits" in values:
        values["traits"] = body.traits.model_dump() if body.traits else {}
    apply(animal, values)
    try:
        check_species_fields(animal.species, animal.size, animal.fiv_felv)
    except ValueError as e:
        raise unprocessable(str(e)) from e
    session.add(animal)
    session.commit()
    session.refresh(animal)
    return _admin_animal(session, animal)


@router.delete("/animals/{animal_id}", **NO_CONTENT)
def delete_animal(animal_id: uuid.UUID, session: SessionDep):
    animal = get_or_404(session, Animal, animal_id, lock=True)
    soft_delete(session, animal, _animal_children(session, animal))
    session.commit()


@router.post("/animals/{animal_id}/restore", response_model=AnimalAdminRead)
def restore_animal(animal_id: uuid.UUID, session: SessionDep):
    animal = get_or_404(session, Animal, animal_id, deleted=True, lock=True)
    restore(session, animal, _animal_children(session, animal))
    session.commit()
    session.refresh(animal)
    return _admin_animal(session, animal)


@router.get("/animals/{animal_id}/timeline", response_model=list[TimelineRead])
def admin_animal_timeline(animal_id: uuid.UUID, session: SessionDep):
    get_or_404(session, Animal, animal_id)
    entries = session.exec(
        select(TimelineEntry)
        .where(TimelineEntry.animal_id == animal_id)
        .order_by(col(TimelineEntry.occurred_at).desc(), col(TimelineEntry.created_at).desc())
    )
    return timeline_reads(session, list(entries), admin=True)


@router.get("/animals/{animal_id}/photos", response_model=list[PhotoAdminRead])
def admin_animal_photos(animal_id: uuid.UUID, session: SessionDep):
    """Every live photo of the animal: gallery and timeline ones."""
    get_or_404(session, Animal, animal_id)
    rows = session.exec(
        select(Photo)
        .where(Photo.animal_id == animal_id)
        .order_by(col(Photo.position).asc().nulls_last(), Photo.created_at)
    )
    return [photo_admin_read(p) for p in rows]


# --- timeline -----------------------------------------------------------------


def _check_status_change(animal: Animal, new_status: AnimalStatus | None) -> None:
    """Spec §5: Adotado and Em LT have their own flows; leaving Adotado is
    only through devolução or Óbito."""
    if new_status is None:
        return
    if new_status in FLOW_STATUSES:
        raise unprocessable("Use Registrar adoção ou Mudança de LT para esse status.")
    if animal.status == AnimalStatus.adopted and new_status != AnimalStatus.deceased:
        raise conflict(f"{animal.name} está adotado(a): use Registrar devolução.")


def _attach_photo(session: Session, entry: TimelineEntry, photo_id: uuid.UUID | None) -> None:
    if photo_id is None:
        return
    photo = get_or_404(session, Photo, photo_id, msg="Foto não encontrada.")
    if photo.owner_kind != PhotoOwnerKind.timeline or photo.animal_id != entry.animal_id:
        raise unprocessable("Essa foto não é de uma atualização deste animal.")
    other = session.exec(
        select(TimelineEntry.id)
        .where(TimelineEntry.photo_id == photo_id, TimelineEntry.id != entry.id)
        .execution_options(**INCLUDE_DELETED)
    ).first()
    if other is not None:
        raise conflict("Essa foto já está em outra atualização.")
    photo.is_public = entry.is_public
    session.add(photo)


def _entry_read(session: Session, entry: TimelineEntry) -> TimelineRead:
    return timeline_reads(session, [entry], admin=True)[0]


@router.post("/timeline", response_model=TimelineRead, status_code=status.HTTP_201_CREATED)
def create_entry(body: TimelineCreate, session: SessionDep):
    animal = get_or_404(session, Animal, body.animal_id, lock=True, msg="Animal não encontrado.")
    _check_status_change(animal, body.new_status)
    entry = TimelineEntry.model_validate(row_values(body))
    _attach_photo(session, entry, body.photo_id)
    if body.new_status is not None:
        # The action sets the status, whatever the entry's date (spec §5).
        animal.status = body.new_status
        session.add(animal)
        # TODO(phase 2): Óbito also closes any open foster stay.
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)


@router.patch("/timeline/{entry_id}", response_model=TimelineRead)
def update_entry(entry_id: uuid.UUID, body: TimelineUpdate, session: SessionDep):
    entry = get_or_404(session, TimelineEntry, entry_id)
    values = row_values(body, exclude_unset=True)
    old_photo_id = entry.photo_id
    apply(entry, values)
    if "photo_id" in values and old_photo_id and old_photo_id != entry.photo_id:
        # A replaced photo goes with the entry's history: deleted, restorable.
        old = session.exec(select(Photo).where(Photo.id == old_photo_id)).first()
        if old is not None:
            soft_delete(session, old)
    if entry.photo_id and ("photo_id" in values or "is_public" in values):
        _attach_photo(session, entry, entry.photo_id)
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)


def _entry_photo(session: Session, entry: TimelineEntry) -> list[Photo]:
    if entry.photo_id is None:
        return []
    photo = session.exec(
        select(Photo).where(Photo.id == entry.photo_id).execution_options(**INCLUDE_DELETED)
    ).first()
    return [photo] if photo else []


@router.delete("/timeline/{entry_id}", **NO_CONTENT)
def delete_entry(entry_id: uuid.UUID, session: SessionDep):
    """Deleting an entry doesn't undo its status change: the status is the
    animal's, and changes only through a new entry or a flow."""
    entry = get_or_404(session, TimelineEntry, entry_id)
    soft_delete(session, entry, _entry_photo(session, entry))
    session.commit()


@router.post("/timeline/{entry_id}/restore", response_model=TimelineRead)
def restore_entry(entry_id: uuid.UUID, session: SessionDep):
    entry = get_or_404(session, TimelineEntry, entry_id, deleted=True)
    if not alive(session, Animal, entry.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    restore(session, entry, _entry_photo(session, entry))
    session.commit()
    session.refresh(entry)
    return _entry_read(session, entry)


# --- fundraisers ----------------------------------------------------------------


def _fundraiser_read(session: Session, f: Fundraiser) -> FundraiserAdminRead:
    return fundraiser_reads(session, [f], admin=True)[0]


def _check_animal(session: Session, animal_id: uuid.UUID | None) -> None:
    if animal_id is not None:
        get_or_404(session, Animal, animal_id, msg="Animal não encontrado.")


@router.get("/fundraisers", response_model=list[FundraiserAdminRead])
def admin_list_fundraisers(session: SessionDep, status: FundraiserStatus | None = None):
    stmt = select(Fundraiser).order_by(col(Fundraiser.created_at).desc())
    if status:
        stmt = stmt.where(Fundraiser.status == status)
    return fundraiser_reads(session, list(session.exec(stmt)), admin=True)


@router.post("/fundraisers", response_model=FundraiserAdminRead, status_code=status.HTTP_201_CREATED)
def create_fundraiser(body: FundraiserCreate, session: SessionDep):
    _check_animal(session, body.animal_id)
    f = Fundraiser.model_validate(row_values(body))
    session.add(f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


@router.patch("/fundraisers/{fundraiser_id}", response_model=FundraiserAdminRead)
def update_fundraiser(fundraiser_id: uuid.UUID, body: FundraiserUpdate, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id)
    values = row_values(body, exclude_unset=True)
    if "animal_id" in values:
        _check_animal(session, values["animal_id"])
    if "raised_cents" in values:
        values["raised_updated_at"] = utcnow()
    apply(f, values)
    if f.goal_cents is None:
        # No money goal, no progress (spec §4).
        f.raised_cents = None
        f.raised_updated_at = None
    session.add(f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


@router.post("/fundraisers/{fundraiser_id}/close", response_model=FundraiserAdminRead)
def close_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id)
    if f.status != FundraiserStatus.closed:
        f.status = FundraiserStatus.closed
        f.closed_at = utcnow()
        session.add(f)
        session.commit()
        session.refresh(f)
    return _fundraiser_read(session, f)


@router.post("/fundraisers/{fundraiser_id}/reopen", response_model=FundraiserAdminRead)
def reopen_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id)
    if f.status != FundraiserStatus.open:
        f.status = FundraiserStatus.open
        f.closed_at = None
        session.add(f)
        session.commit()
        session.refresh(f)
    return _fundraiser_read(session, f)


@router.delete("/fundraisers/{fundraiser_id}", **NO_CONTENT)
def delete_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    soft_delete(session, get_or_404(session, Fundraiser, fundraiser_id))
    session.commit()


@router.post("/fundraisers/{fundraiser_id}/restore", response_model=FundraiserAdminRead)
def restore_fundraiser(fundraiser_id: uuid.UUID, session: SessionDep):
    f = get_or_404(session, Fundraiser, fundraiser_id, deleted=True)
    if f.animal_id and not alive(session, Animal, f.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    restore(session, f)
    session.commit()
    session.refresh(f)
    return _fundraiser_read(session, f)


# --- photos and private files ----------------------------------------------------


async def _read_limited(file: UploadFile) -> bytes:
    data = await file.read(config.max_upload_bytes + 1)
    if len(data) > config.max_upload_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Arquivo maior que 20 MB.")
    return data


def _gallery(session: Session, animal_id: uuid.UUID) -> list[Photo]:
    return list(
        session.exec(
            select(Photo)
            .where(Photo.animal_id == animal_id, Photo.owner_kind == PhotoOwnerKind.animal)
            .order_by(col(Photo.position).asc().nulls_last(), Photo.created_at)
        )
    )


@router.post("/photos", response_model=PhotoAdminRead, status_code=status.HTTP_201_CREATED)
async def upload_photo(
    session: SessionDep,
    file: Annotated[UploadFile, File()],
    owner_kind: Annotated[PhotoOwnerKind, Form()],
    animal_id: Annotated[uuid.UUID | None, Form()] = None,
    caption: Annotated[str, Form(max_length=300)] = "",
):
    """Gallery photos are public at once; timeline and receipt photos stay
    private until their entry or expense makes them public."""
    if owner_kind in (PhotoOwnerKind.animal, PhotoOwnerKind.timeline):
        if animal_id is None:
            raise unprocessable("Informe o animal.")
        get_or_404(session, Animal, animal_id, lock=True, msg="Animal não encontrado.")
    elif animal_id is not None:
        raise unprocessable("Recibo não pertence a um animal.")
    data = await _read_limited(file)
    try:
        path, width, height = process_upload(data)
    except BadImage as e:
        raise unprocessable(str(e)) from e
    photo = Photo(
        owner_kind=owner_kind,
        animal_id=animal_id,
        path=path,
        width=width,
        height=height,
        caption=caption,
        is_public=owner_kind == PhotoOwnerKind.animal,
    )
    if owner_kind == PhotoOwnerKind.animal:
        existing = _gallery(session, animal_id)
        photo.position = max((p.position or 0 for p in existing), default=-1) + 1
        photo.is_cover = not any(p.is_cover for p in existing)
    session.add(photo)
    session.commit()
    session.refresh(photo)
    return photo_admin_read(photo)


@router.patch("/photos/{photo_id}", response_model=PhotoAdminRead)
def update_photo(photo_id: uuid.UUID, body: PhotoUpdate, session: SessionDep):
    photo = get_or_404(session, Photo, photo_id, msg="Foto não encontrada.")
    values = body.model_dump(exclude_unset=True)
    if (values.keys() & {"position", "is_cover"}) and photo.owner_kind != PhotoOwnerKind.animal:
        raise unprocessable("Ordem e capa são só para a galeria do animal.")
    if values.get("is_cover") is False:
        values.pop("is_cover")  # a cover is replaced, never just removed
    if values.get("is_cover"):
        for other in _gallery(session, photo.animal_id):
            if other.is_cover and other.id != photo.id:
                other.is_cover = False
                session.add(other)
    apply(photo, values)
    session.add(photo)
    session.commit()
    session.refresh(photo)
    return photo_admin_read(photo)


@router.delete("/photos/{photo_id}", **NO_CONTENT)
def delete_photo(photo_id: uuid.UUID, session: SessionDep):
    photo = get_or_404(session, Photo, photo_id, msg="Foto não encontrada.")
    soft_delete(session, photo)
    if photo.is_cover:
        photo.is_cover = False
        rest = [p for p in _gallery(session, photo.animal_id) if p.id != photo.id]
        if rest:
            rest[0].is_cover = True
            session.add(rest[0])
    session.commit()


@router.post("/photos/{photo_id}/restore", response_model=PhotoAdminRead)
def restore_photo(photo_id: uuid.UUID, session: SessionDep):
    photo = get_or_404(session, Photo, photo_id, deleted=True, msg="Foto não encontrada.")
    if photo.animal_id and not alive(session, Animal, photo.animal_id):
        raise conflict(RESTORE_PARENT_FIRST)
    if photo.owner_kind == PhotoOwnerKind.timeline:
        entry = session.exec(
            select(TimelineEntry)
            .where(TimelineEntry.photo_id == photo.id)
            .execution_options(**INCLUDE_DELETED)
        ).first()
        if entry is not None and entry.deleted_at is not None:
            raise conflict("Restaure a atualização primeiro.")
    restore(session, photo)
    if photo.owner_kind == PhotoOwnerKind.animal and not any(
        p.is_cover for p in _gallery(session, photo.animal_id)
    ):
        photo.is_cover = True
    session.commit()
    session.refresh(photo)
    return photo_admin_read(photo)


@router.get("/files/{file_id}")
def get_file(file_id: uuid.UUID, session: SessionDep, v: Literal["1600", "480", "og"] = "1600"):
    """Any photo, public or not, deleted ones included (Lixeira previews).
    Private adoption terms join here in phase 2."""
    photo = get_or_404(session, Photo, file_id, deleted=True, msg="Arquivo não encontrado.")
    suffix, _, fmt = VARIANTS[v]
    found = locate(photo.path, suffix)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
    return FileResponse(found, media_type="image/webp" if fmt == "WEBP" else "image/jpeg")


# --- settings -----------------------------------------------------------------------


@router.put("/settings", response_model=SettingsRead)
def update_settings(body: SettingsUpdate, session: SessionDep):
    row = load_settings(session)
    apply(row, body.model_dump())
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


# --- Lixeira --------------------------------------------------------------------------

TRASH_DAYS = 30


class TrashItem(BaseModel):
    entity: Literal["animal", "photo", "timeline"]
    id: uuid.UUID
    label: str
    animal_id: uuid.UUID | None
    deleted_at: datetime


@router.get("/trash", response_model=list[TrashItem])
def trash(session: SessionDep):
    """Deleted in the last 30 days: animals, photos and timeline entries
    (expenses join in phase 3; anything else is restored with the CLI). Children deleted together with their
    animal aren't listed on their own: restoring the animal brings them back."""
    since = utcnow() - timedelta(days=TRASH_DAYS)
    q = INCLUDE_DELETED
    animals = {
        a.id: a
        for a in session.exec(
            select(Animal).where(col(Animal.deleted_at).is_not(None)).execution_options(**q)
        )
    }

    def with_parent(animal_id, deleted_at) -> bool:
        parent = animals.get(animal_id)
        return parent is not None and parent.deleted_at == deleted_at

    items = [
        TrashItem(entity="animal", id=a.id, label=a.name, animal_id=None, deleted_at=a.deleted_at)
        for a in animals.values()
        if a.deleted_at >= since
    ]
    entry_photo_ids = set()
    for e in session.exec(
        select(TimelineEntry).where(col(TimelineEntry.deleted_at) >= since).execution_options(**q)
    ):
        if e.photo_id:
            entry_photo_ids.add((e.photo_id, e.deleted_at))
        if not with_parent(e.animal_id, e.deleted_at):
            items.append(
                TrashItem(
                    entity="timeline",
                    id=e.id,
                    label=e.text[:80] or e.type,
                    animal_id=e.animal_id,
                    deleted_at=e.deleted_at,
                )
            )
    for p in session.exec(select(Photo).where(col(Photo.deleted_at) >= since).execution_options(**q)):
        if not with_parent(p.animal_id, p.deleted_at) and (p.id, p.deleted_at) not in entry_photo_ids:
            items.append(
                TrashItem(
                    entity="photo",
                    id=p.id,
                    label=p.caption or "Foto",
                    animal_id=p.animal_id,
                    deleted_at=p.deleted_at,
                )
            )
    items.sort(key=lambda i: i.deleted_at, reverse=True)
    return items
