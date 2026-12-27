"""Admins: the team list, invite links and deactivation (spec §3, "Team and
permissions", stage A). Canceling an invite needs no password confirmation."""

import uuid
from datetime import datetime

from fastapi import HTTPException, Request, status
from pydantic import BaseModel
from sqlmodel import Field, SQLModel, col, delete, select

from app.auth import (
    AdminUser,
    PasswordTurn,
    client_ip,
    end_sessions,
    login_limiter,
    password_identity,
    verify_password,
)
from app.crud import conflict, get_or_404
from app.db import SessionDep, audit
from app.invites import create_invite, invite_url
from app.models.user import AdminInvite, Role, User
from app.routers.admin import admin_router
from app.timeutil import utcnow

# Most of these check the password; the lists just take a quick turn too.
router = admin_router("/users", PasswordTurn)


class UserAdminRead(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: Role
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


class InviteRead(BaseModel):
    id: uuid.UUID
    created_at: datetime
    expires_at: datetime
    created_by_name: str | None


class InviteCreated(InviteRead):
    url: str


class PasswordCheck(SQLModel):
    current_password: str = Field(max_length=200)


def _check_password(body: PasswordCheck, user: User, request: Request, session) -> None:
    """The admin types their password again; rate limited like the login."""
    if not login_limiter.hit(f"ip:{client_ip(request)}", f"email:{user.email}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitas tentativas. Espere um minuto.")
    if not verify_password(password_identity(session, user), body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha incorreta.")


def _pending_invites(session) -> list[AdminInvite]:
    return list(
        session.exec(
            select(AdminInvite)
            .where(col(AdminInvite.used_at).is_(None), AdminInvite.expires_at > utcnow())
            .order_by(col(AdminInvite.created_at).desc())
        )
    )


def _invite_read(invite: AdminInvite, names: dict[uuid.UUID, str]) -> InviteRead:
    return InviteRead(
        id=invite.id,
        created_at=invite.created_at,
        expires_at=invite.expires_at,
        created_by_name=names.get(invite.created_by) if invite.created_by else None,
    )


@router.get("", response_model=list[UserAdminRead])
def list_users(session: SessionDep):
    """Active first, then by name."""
    users = session.exec(select(User)).all()
    return sorted(users, key=lambda u: (not u.is_active, u.name.lower()))


@router.get("/invites", response_model=list[InviteRead])
def list_invites(session: SessionDep):
    names = {u.id: u.name for u in session.exec(select(User))}
    return [_invite_read(i, names) for i in _pending_invites(session)]


@router.post("/invites", response_model=InviteCreated, status_code=status.HTTP_201_CREATED)
def new_invite(body: PasswordCheck, admin: AdminUser, request: Request, session: SessionDep):
    """The link is shown once: only the token's hash is kept."""
    _check_password(body, admin, request, session)
    token, invite = create_invite(session, created_by=admin.id)
    session.commit()
    session.refresh(invite)
    base = _invite_read(invite, {admin.id: admin.name})
    return InviteCreated(**base.model_dump(), url=invite_url(token))


@router.delete("/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_invite(invite_id: uuid.UUID, session: SessionDep):
    """An unused invite is removed for real; a used one is the record of who joined."""
    session.exec(
        delete(AdminInvite).where(col(AdminInvite.id) == invite_id, col(AdminInvite.used_at).is_(None))
    )
    session.commit()


def _lock_pair(session, admin: User, target_id: uuid.UUID) -> User:
    """Locks both rows, in id order: two admins deactivating each other at the
    same moment can't leave the group with no active admin."""
    ids = sorted({admin.id, target_id})
    rows = {
        u.id: u
        for u in session.exec(
            select(User).where(col(User.id).in_(ids)).order_by(col(User.id)).with_for_update()
        )
    }
    for u in rows.values():
        session.refresh(u)
    if target_id not in rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Admin não encontrado.")
    if not rows[admin.id].is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar.")
    return rows[target_id]


@router.post("/{user_id}/deactivate", response_model=UserAdminRead)
def deactivate(
    user_id: uuid.UUID, body: PasswordCheck, admin: AdminUser, request: Request, session: SessionDep
):
    """Ends their sessions at once. Users are never deleted (their ids are in
    created_by and the audit log). Nobody deactivates themselves, so there is
    always an active admin left: the one who did it."""
    get_or_404(session, User, user_id, msg="Admin não encontrado.")
    _check_password(body, admin, request, session)
    if user_id == admin.id:
        raise conflict("Você não pode desativar a sua própria conta.")
    target = _lock_pair(session, admin, user_id)
    if target.is_active:
        target.is_active = False
        session.add(target)
        end_sessions(session, target.id)
        audit(session, "deactivate", "users", target.id)
    session.commit()
    session.refresh(target)
    return target


@router.post("/{user_id}/reactivate", response_model=UserAdminRead)
def reactivate(
    user_id: uuid.UUID, body: PasswordCheck, admin: AdminUser, request: Request, session: SessionDep
):
    get_or_404(session, User, user_id, msg="Admin não encontrado.")
    _check_password(body, admin, request, session)
    target = _lock_pair(session, admin, user_id)
    if not target.is_active:
        target.is_active = True
        session.add(target)
        audit(session, "reactivate", "users", target.id)
    session.commit()
    session.refresh(target)
    return target
