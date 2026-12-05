"""Nightly database and file maintenance (spec §7–9)."""

import re
from datetime import datetime, timedelta

from sqlmodel import Session, col, select

from app import cloudflare
from app.crud import TRASH_DAYS
from app.db import INCLUDE_DELETED, engine
from app.erasure import ErasureError, replay, uploaded_ids
from app.media_lock import media_lock
from app.models.adoption import Adoption
from app.models.animal import Animal
from app.models.bazaar import BazaarItem
from app.models.expense import Expense
from app.models.foster_stay import FosterStay
from app.models.fundraiser import Fundraiser
from app.models.photo import Photo
from app.models.private_file import PrivateFile
from app.models.timeline import TimelineEntry
from app.photos import file_names, private_dir, public_dir, reconcile
from app.timeutil import utcnow

_SOFT_DELETED = (TimelineEntry, Fundraiser, Adoption, FosterStay, Expense, Photo)
_MANAGED_FILENAME = re.compile(r"[0-9a-f]{32}(?:_480\.webp|\.(?:webp|jpg|pdf))")


def _purge_rows(session: Session, now: datetime) -> tuple[int, set[str]]:
    cutoff = now - timedelta(days=TRASH_DAYS)
    animals = session.exec(
        select(Animal)
        .where(col(Animal.deleted_at) < cutoff, col(Animal.purged_at).is_(None))
        .with_for_update()
        .execution_options(**INCLUDE_DELETED)
    ).all()
    for animal in animals:
        animal.name = "Animal removido"
        animal.age_estimate = animal.found_location = animal.current_location = ""
        animal.description = animal.private_notes = ""
        animal.traits = []
        animal.size = animal.fiv_felv = None
        animal.purged_at = now

    # Bazaar items stay as tombstones too, so their slugs stay taken (spec §8).
    items = session.exec(
        select(BazaarItem)
        .where(col(BazaarItem.deleted_at) < cutoff, col(BazaarItem.purged_at).is_(None))
        .with_for_update()
        .execution_options(**INCLUDE_DELETED)
    ).all()
    for item in items:
        item.name = "Item removido"
        item.description = item.details = ""
        item.price_cents = item.whatsapp = None
        item.purged_at = now

    count = len(animals) + len(items)
    retired_files: set[str] = set()
    for model in _SOFT_DELETED:
        rows = session.exec(
            select(model)
            .where(col(model.deleted_at) < cutoff)
            .with_for_update()
            .execution_options(**INCLUDE_DELETED)
        ).all()
        for row in rows:
            if isinstance(row, Photo):
                cloudflare.queue(session, row.path)
                retired_files.update(file_names(row.path))
            session.delete(row)
        count += len(rows)

    session.flush()
    referenced = select(Adoption.id).where(Adoption.term_file_id == PrivateFile.id).exists()
    files = session.exec(
        select(PrivateFile)
        .where(col(PrivateFile.created_at) < now - timedelta(days=1), ~referenced)
        .with_for_update()
        .execution_options(**INCLUDE_DELETED)
    ).all()
    for file in files:
        # Recheck after locking to see terms attached by a concurrent transaction.
        in_use = session.exec(
            select(Adoption.id).where(Adoption.term_file_id == file.id).execution_options(**INCLUDE_DELETED)
        ).first()
        if in_use is None:
            retired_files.add(file.path)
            session.delete(file)
            count += 1
    session.commit()
    return count, retired_files


def _remove_orphans(session: Session, older_than: datetime, retired_files: set[str]) -> int:
    """Retry file removals after a crash and discard old, incomplete uploads."""
    with media_lock():
        photos = session.exec(select(Photo.path).execution_options(**INCLUDE_DELETED))
        names = {name for path in photos for name in file_names(path)}
        names.update(session.exec(select(PrivateFile.path)))
        count = 0
        for directory in (public_dir(), private_dir()):
            for file in directory.iterdir():
                if (
                    file.name not in names
                    and _MANAGED_FILENAME.fullmatch(file.name)
                    and (file.name in retired_files or file.stat().st_mtime < older_than.timestamp())
                ):
                    file.unlink(missing_ok=True)
                    count += 1
        return count


def nightly() -> tuple[int, int, int, int]:
    now = utcnow()
    erasure_error = None
    erased = 0
    with media_lock("maintenance"), Session(engine) as session:
        try:
            ids = uploaded_ids()
        except ErasureError as e:
            erasure_error = e
        else:
            erased = replay(session, ids)
        purged, retired_files = _purge_rows(session, now)
        moved = reconcile(session)
        session.commit()
        removed = _remove_orphans(session, now - timedelta(days=1), retired_files)
    while cloudflare.drain():
        pass
    if erasure_error is not None:
        raise erasure_error
    return erased, purged, moved, removed
