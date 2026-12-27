"""LGPD erasure (spec §7).

Erasing a person is real, not a soft delete. Before the transaction commits,
their id is appended to the erasure list (next to the master secret, outside
the database) and that file is copied off-site. If either step fails nothing
is erased. `replay-erasures` re-applies the list after a restore, so a backup
never brings an erased person back.
"""

import os
import shlex
import subprocess
import uuid
from pathlib import Path

from sqlmodel import Session, col, select

from app.config import config
from app.db import INCLUDE_DELETED
from app.media_lock import media_lock
from app.models.adoption import Adoption
from app.models.person import ANONYMIZED_NAME, Person
from app.models.private_file import PrivateFile
from app.private_files import delete_file
from app.relations import has_history
from app.timeutil import utcnow


class ErasureError(RuntimeError):
    pass


def record(person_id: uuid.UUID) -> None:
    """Append the id durably and copy the list off-site. Raises ErasureError."""
    path = config.erasure_list
    with media_lock("erasures"):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(f"{person_id}\n")
                f.flush()
                os.fsync(f.fileno())
        except OSError as e:
            raise ErasureError(f"Não foi possível gravar a lista de exclusões: {e}") from e
        if config.erasure_upload_cmd:
            _upload_list()


def _upload_list() -> None:
    cmd = [*shlex.split(config.erasure_upload_cmd), str(config.erasure_list)]
    try:
        config.erasure_list.touch(exist_ok=True)
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        raise ErasureError("Não foi possível copiar a lista de exclusões para o backup externo.") from e


def uploaded_ids() -> list[uuid.UUID]:
    """Read only the IDs covered by the snapshot just uploaded."""
    if not config.erasure_upload_cmd:
        return []
    with media_lock("erasures"):
        _upload_list()
        return listed_ids()


def listed_ids(path: Path | None = None) -> list[uuid.UUID]:
    path = path or config.erasure_list
    if not path.exists():
        return []
    ids: list[uuid.UUID] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            ids.append(uuid.UUID(line))
    return list(dict.fromkeys(ids))


def erase(session: Session, person: Person) -> list[str]:
    """Delete the person if they have no history, else anonymize them and
    their adoption details. Covers soft-deleted rows. Returns the names of
    private files to remove after the commit. Idempotent."""
    if not has_history(session, person.id):
        session.delete(person)
        return []
    person.full_name = ANONYMIZED_NAME
    for field in ("whatsapp", "street", "number", "complement", "neighborhood", "city", "cep", "notes"):
        setattr(person, field, "")
    person.cpf_encrypted = None
    person.cpf_hash = None
    person.anonymized_at = person.anonymized_at or utcnow()
    session.add(person)

    files: list[str] = []
    adoptions = session.exec(
        select(Adoption).where(Adoption.person_id == person.id).execution_options(**INCLUDE_DELETED)
    ).all()
    term_ids = [a.term_file_id for a in adoptions if a.term_file_id]
    for a in adoptions:
        a.return_reason = None
        a.notes = ""
        a.term_file_id = None
        session.add(a)
    if term_ids:
        # Older records may share a term. Never remove another adoption's file.
        session.flush()
        referenced = select(Adoption.id).where(Adoption.term_file_id == PrivateFile.id).exists()
        unused = (
            select(PrivateFile)
            .where(col(PrivateFile.id).in_(term_ids), ~referenced)
            .execution_options(**INCLUDE_DELETED)
        )
        for pf in session.exec(unused):
            files.append(pf.path)
            session.delete(pf)
    return files


def erase_and_record(session: Session, person: Person) -> None:
    """The whole erasure: changes, list, commit, then files. Raises ErasureError
    (with the session rolled back) if the list can't be written or copied."""
    person_id = person.id
    files = erase(session, person)
    session.flush()
    try:
        record(person_id)
    except ErasureError:
        session.rollback()
        raise
    session.commit()
    for name in files:
        delete_file(name)


def replay(session: Session, ids: list[uuid.UUID]) -> int:
    """Finish every listed erasure that isn't complete. Returns how many changed."""
    changed = 0
    for person_id in ids:
        person = session.get(Person, person_id)
        if person is None:
            continue
        already = (
            person.anonymized_at is not None and person.full_name == ANONYMIZED_NAME and not person.cpf_hash
        )
        files = erase(session, person)  # always: also clears rows a restore brought back
        session.commit()
        for name in files:
            delete_file(name)
        changed += not already
    return changed
