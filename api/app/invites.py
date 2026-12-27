"""Admin invites: a link with a one-time token instead of creating the
account for someone. The token expires after INVITE_TTL or at the first
registration, whichever comes first."""

import secrets
import uuid
from datetime import timedelta

from sqlmodel import Session, col, select, update

from app.auth import token_hash
from app.config import config
from app.models.user import AdminInvite
from app.timeutil import utcnow

INVITE_TTL = timedelta(hours=24)


def invite_url(token: str) -> str:
    # The browser keeps the fragment out of HTTP requests and proxy logs.
    return f"{config.public_base_url.rstrip('/')}/convite/#{token}"


def create_invite(session: Session, created_by: uuid.UUID | None = None) -> tuple[str, AdminInvite]:
    """Returns the token (shown once, never stored) and its row."""
    token = secrets.token_urlsafe(32)
    invite = AdminInvite(
        token_hash=token_hash(token), expires_at=utcnow() + INVITE_TTL, created_by=created_by
    )
    session.add(invite)
    return token, invite


def usable_invite(session: Session, token: str) -> AdminInvite | None:
    return session.exec(
        select(AdminInvite).where(
            AdminInvite.token_hash == token_hash(token),
            col(AdminInvite.used_at).is_(None),
            AdminInvite.expires_at > utcnow(),
        )
    ).first()


def claim_invite(session: Session, token: str, user_id: uuid.UUID) -> bool:
    """Marks the invite used, atomically: of two registrations racing on the
    same link, only one gets True."""
    result = session.exec(
        update(AdminInvite)
        .where(
            col(AdminInvite.token_hash) == token_hash(token),
            col(AdminInvite.used_at).is_(None),
            col(AdminInvite.expires_at) > utcnow(),
        )
        .values(used_at=utcnow(), used_by=user_id)
    )
    return result.rowcount == 1
