"""Engine, request sessions and the ORM-wide hooks:

- the default soft-delete filter (spec §8): every SELECT hides rows whose
  `deleted_at` is set, unless executed with `include_deleted=True`;
- `created_by`/`updated_by` stamping from `session.info["user_id"]`;
- the audit log (changed field names only, spec §7).
"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import event, inspect
from sqlalchemy.orm import ORMExecuteState, with_loader_criteria
from sqlmodel import Session, SQLModel, create_engine

from app.config import config
from app.models.audit import AuditLog
from app.models.mixins import SoftDeleteMixin, TimestampMixin
from app.timeutil import utcnow

# Connections kept open, plus extra ones opened under load and closed afterwards.
POOL_SIZE = 5
MAX_OVERFLOW = 10

engine = create_engine(
    config.database_url,
    echo=config.sql_echo,
    pool_pre_ping=True,
    pool_size=POOL_SIZE,
    max_overflow=MAX_OVERFLOW,
)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
    if session.info.get("purge_committed"):
        from app.cloudflare import drain

        drain()


# At most one request session per pooled connection; the other requests wait
# their turn in the event loop. Without the limit they would wait for a connection
# inside a worker thread, and a burst could take every thread: the requests that
# hold the connections then have no thread to finish in, and the API stalls until
# the pool times out. Always use SessionDep: a second Depends(get_session) would
# count separately.
SessionDep = Annotated[Session, Depends(get_session, max_concurrency=POOL_SIZE + MAX_OVERFLOW)]

INCLUDE_DELETED = {"include_deleted": True}


def _soft_delete_classes() -> list[type]:
    return [m.class_ for m in SQLModel._sa_registry.mappers if issubclass(m.class_, SoftDeleteMixin)]


@event.listens_for(Session, "do_orm_execute")
def _hide_soft_deleted(state: ORMExecuteState) -> None:
    if state.is_select and not state.execution_options.get("include_deleted", False):
        state.statement = state.statement.options(
            *(
                with_loader_criteria(cls, lambda c: c.deleted_at.is_(None), include_aliases=True)
                for cls in _soft_delete_classes()
            )
        )


# Tables whose changes are not audited (noise or the log itself).
_NOT_AUDITED = {"audit_log", "sessions", "pending_purges"}
# Columns that change as bookkeeping, not as an edit.
_BOOKKEEPING = {"created_at", "updated_at", "created_by", "updated_by", "last_login_at", "last_used_at"}


def _changed_fields(obj) -> list[str]:
    state = inspect(obj)
    return sorted(
        attr.key
        for attr in state.mapper.column_attrs
        if attr.key not in _BOOKKEEPING and state.attrs[attr.key].history.has_changes()
    )


@event.listens_for(Session, "before_flush")
def _stamp_and_audit(session: Session, _ctx, _instances) -> None:
    user_id = session.info.get("user_id")
    now = utcnow()
    log: list[AuditLog] = []

    for obj in list(session.new):
        if not isinstance(obj, TimestampMixin) or isinstance(obj, AuditLog):
            continue
        obj.created_by = obj.created_by or user_id
        obj.updated_by = obj.updated_by or user_id
        if obj.__tablename__ not in _NOT_AUDITED:
            log.append(_entry(user_id, "create", obj, _changed_fields(obj)))

    for obj in list(session.dirty):
        if not isinstance(obj, TimestampMixin) or isinstance(obj, AuditLog):
            continue
        changed = _changed_fields(obj)
        if not changed:
            continue
        obj.updated_at = now
        obj.updated_by = user_id
        if obj.__tablename__ in _NOT_AUDITED:
            continue
        action = "update"
        if "deleted_at" in changed:
            action = "delete" if obj.deleted_at is not None else "restore"
        log.append(_entry(user_id, action, obj, changed))

    for obj in list(session.deleted):
        if isinstance(obj, TimestampMixin) and obj.__tablename__ not in _NOT_AUDITED:
            log.append(_entry(user_id, "purge", obj, []))

    session.add_all(log)


def _entry(user_id, action: str, obj, changed: list[str]) -> AuditLog:
    return AuditLog(
        user_id=user_id,
        action=action,
        entity=obj.__tablename__,
        entity_id=str(obj.id),
        diff={"changed": changed},
        created_by=user_id,
        updated_by=user_id,
    )


def audit(session: Session, action: str, entity: str, entity_id, **diff) -> None:
    """Record an action that isn't a row change (e.g. opening a private file)."""
    user_id = session.info.get("user_id")
    session.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity=entity,
            entity_id=str(entity_id),
            diff=diff,
            created_by=user_id,
            updated_by=user_id,
        )
    )
