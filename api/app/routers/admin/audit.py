"""Atividade: the audit log, newest first (spec §7, §12). The log keeps only
ids and changed field names; the names shown here are looked up now, so an
erased person shows as erased."""

import uuid
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import cast
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import col, or_, select

from app.db import INCLUDE_DELETED, SessionDep
from app.models.adoption import Adoption
from app.models.animal import Animal
from app.models.audit import AuditLog
from app.models.bazaar import BazaarItem
from app.models.expense import Expense
from app.models.foster_stay import FosterStay
from app.models.fundraiser import Fundraiser
from app.models.person import Person
from app.models.photo import Photo
from app.models.private_file import PrivateFile
from app.models.timeline import TimelineEntry
from app.models.user import User, UserIdentity
from app.routers.admin import admin_router
from app.timeutil import TZ

router = admin_router("/audit")

PAGE = 50


class AuditItem(BaseModel):
    id: uuid.UUID
    at: datetime
    user_id: uuid.UUID | None
    user_name: str | None
    action: str
    entity: str
    entity_id: str
    changed: list[str]
    # What the row is about ("Luna", "Luna · Ana Souza"); null if it's gone.
    label: str | None
    # The animal it belongs to, to link to its page.
    animal_slug: str | None


class AuditPage(BaseModel):
    items: list[AuditItem]
    # Pass as ?before= for the next page; null at the end.
    next: str | None


def _cursor(row: AuditLog) -> str:
    return f"{row.created_at.isoformat()}_{row.id}"


def _parse_cursor(value: str) -> tuple[datetime, uuid.UUID]:
    try:
        at, id_ = value.rsplit("_", 1)
        return datetime.fromisoformat(at), uuid.UUID(id_)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Cursor inválido.") from None


def _uuid(value: str) -> uuid.UUID | None:
    """entity_id is text: every table here uses UUIDs except settings (1)."""
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


class _Labels:
    """Batch lookups of what each entry is about, deleted rows included."""

    def __init__(self, session, rows: list[AuditLog]):
        self.session = session
        ids: dict[str, list[uuid.UUID]] = defaultdict(list)
        for r in rows:
            if id_ := _uuid(r.entity_id):
                ids[r.entity].append(id_)
        self.users = {u.id: u.name for u in session.exec(select(User))}
        self.people = self._load(Person, ids["people"])
        self.timeline = self._load(TimelineEntry, ids["timeline"])
        self.photos = self._load(Photo, ids["photos"])
        self.expenses = self._load(Expense, ids["expenses"])
        self.fundraisers = self._load(Fundraiser, ids["fundraisers"])
        self.adoptions = self._load(Adoption, ids["adoptions"])
        self.stays = self._load(FosterStay, ids["foster_stays"])
        self.files = self._load(PrivateFile, ids["private_files"])
        self.identities = self._load(UserIdentity, ids["user_identities"])
        # Second hop: people of adoptions and stays, and every animal mentioned.
        more_people = [r.person_id for r in (*self.adoptions.values(), *self.stays.values())]
        self.people |= self._load(Person, [p for p in more_people if p not in self.people])
        animal_ids = list(ids["animals"])
        for group in (
            self.timeline,
            self.photos,
            self.expenses,
            self.fundraisers,
            self.adoptions,
            self.stays,
        ):
            animal_ids += [r.animal_id for r in group.values() if r.animal_id]
        self.animals = self._load(Animal, animal_ids)
        item_ids = list(ids["bazaar_items"]) + [
            p.bazaar_item_id for p in self.photos.values() if p.bazaar_item_id
        ]
        self.items = self._load(BazaarItem, item_ids)

    def _load(self, model, ids: list[uuid.UUID]) -> dict:
        if not ids:
            return {}
        rows = self.session.exec(
            select(model).where(col(model.id).in_(set(ids))).execution_options(**INCLUDE_DELETED)
        )
        return {r.id: r for r in rows}

    def _person(self, id_) -> str | None:
        p = self.people.get(id_)
        if p is None:
            return None
        return "Pessoa removida" if p.anonymized_at else p.full_name

    def _animal(self, id_) -> Animal | None:
        return self.animals.get(id_) if id_ else None

    def of(self, r: AuditLog) -> tuple[str | None, str | None]:
        """(label, animal slug)"""
        id_ = _uuid(r.entity_id)
        if id_ is None:
            return None, None
        e = r.entity
        if e == "animals":
            a = self._animal(id_)
            return (a.name, a.slug) if a else (None, None)
        if e == "people":
            return self._person(id_), None
        if e == "users":
            return self.users.get(id_), None
        if e == "user_identities":
            i = self.identities.get(id_)
            return (self.users.get(i.user_id) if i else None), None
        if e == "bazaar_items":
            b = self.items.get(id_)
            return (b.name if b else None), None
        if e == "private_files":
            f = self.files.get(id_)
            return (f.kind if f else None), None
        row = {
            "timeline": self.timeline,
            "photos": self.photos,
            "expenses": self.expenses,
            "fundraisers": self.fundraisers,
            "adoptions": self.adoptions,
            "foster_stays": self.stays,
        }.get(e, {}).get(id_)
        if row is None:
            return None, None
        animal = self._animal(getattr(row, "animal_id", None))
        parts: list[str] = []
        if e == "expenses":
            parts.append(row.description)
        elif e == "fundraisers":
            parts.append(row.title)
        elif e == "photos" and row.bazaar_item_id and (b := self.items.get(row.bazaar_item_id)):
            parts.append(b.name)
        if animal and not (e == "fundraisers" and animal.name in row.title):
            parts.insert(0, animal.name)
        if e in ("adoptions", "foster_stays") and (name := self._person(row.person_id)):
            parts.append(name)
        return (" · ".join(p for p in parts if p) or None), (animal.slug if animal else None)


@router.get("", response_model=AuditPage)
def audit_log(
    session: SessionDep,
    before: str | None = None,
    user_id: uuid.UUID | None = None,
    since: date | None = None,
    until: date | None = None,
    limit: int = Query(PAGE, ge=1, le=200),
):
    """`since` and `until` are days in America/Bahia, both included."""
    stmt = select(AuditLog).where(
        # Shown by the entries that stand for them: deactivate / reactivate,
        # the account created from an invite.
        ~(
            (col(AuditLog.entity) == "users")
            & (col(AuditLog.action) == "update")
            & (col(AuditLog.diff) == cast({"changed": ["is_active"]}, JSONB))
        ),
        ~((col(AuditLog.entity) == "user_identities") & (col(AuditLog.action) == "create")),
        ~((col(AuditLog.entity) == "admin_invites") & (col(AuditLog.action) == "update")),
    )
    if before:
        at, id_ = _parse_cursor(before)
        stmt = stmt.where(
            or_(col(AuditLog.created_at) < at, (col(AuditLog.created_at) == at) & (col(AuditLog.id) < id_))
        )
    if user_id:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if since:
        stmt = stmt.where(col(AuditLog.created_at) >= datetime.combine(since, time(0), TZ))
    if until:
        stmt = stmt.where(col(AuditLog.created_at) < datetime.combine(until + timedelta(days=1), time(0), TZ))
    rows = list(
        session.exec(stmt.order_by(col(AuditLog.created_at).desc(), col(AuditLog.id).desc()).limit(limit + 1))
    )
    more = len(rows) > limit
    rows = rows[:limit]
    labels = _Labels(session, rows)
    items = []
    for r in rows:
        label, slug = labels.of(r)
        items.append(
            AuditItem(
                id=r.id,
                at=r.created_at,
                user_id=r.user_id,
                user_name=labels.users.get(r.user_id) if r.user_id else None,
                action=r.action,
                entity=r.entity,
                entity_id=r.entity_id,
                changed=list(r.diff.get("changed", [])),
                label=label,
                animal_slug=slug,
            )
        )
    return AuditPage(items=items, next=_cursor(rows[-1]) if more and rows else None)
