from fastapi import APIRouter, Body, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import func, select

from app.auth import (
    CurrentUser,
    PasswordTurn,
    UserSessionDep,
    clear_cookie,
    client_ip,
    end_sessions,
    login_limiter,
    password_identity,
    set_password,
    start_session,
    verify_password,
)
from app.db import SessionDep
from app.invites import claim_invite, usable_invite
from app.models.user import InviteRegister, LoginRequest, PasswordChange, Role, User, UserRead
from app.timeutil import utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])

_BAD_LOGIN = "E-mail ou senha incorretos."
_BAD_INVITE = "Este convite não vale mais: ele expira em 24 horas e só pode ser usado uma vez. Peça um novo."


@router.post("/login", response_model=UserRead, dependencies=[PasswordTurn])
def login(body: LoginRequest, request: Request, response: Response, session: SessionDep):
    email = body.email.strip().lower()
    if not login_limiter.hit(f"ip:{client_ip(request)}", f"email:{email}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitas tentativas. Espere um minuto.")
    user = session.exec(select(User).where(func.lower(User.email) == email)).first()
    identity = password_identity(session, user) if user and user.is_active else None
    # verify_password always hashes, so unknown users take as long as wrong passwords.
    if not verify_password(identity, body.password) or user is None or identity is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _BAD_LOGIN)
    now = utcnow()
    user.last_login_at = now
    identity.last_used_at = now
    session.add_all([user, identity])
    start_session(session, user, request, response)
    session.commit()
    session.refresh(user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(row: UserSessionDep, response: Response, session: SessionDep):
    session.delete(row)
    session.commit()
    clear_cookie(response)


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return user


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT, dependencies=[PasswordTurn])
def change_password(body: PasswordChange, user: CurrentUser, row: UserSessionDep, session: SessionDep):
    if not verify_password(password_identity(session, user), body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta.")
    set_password(session, user, body.new_password)
    end_sessions(session, user.id, keep=row)
    session.commit()


@router.post("/check-invite", status_code=status.HTTP_204_NO_CONTENT)
def check_invite(request: Request, session: SessionDep, token: str = Body(embed=True)):
    _check_invite(token, request, session)


@router.get("/invites/{token}", status_code=status.HTTP_204_NO_CONTENT, deprecated=True)
def _check_invite(token: str, request: Request, session: SessionDep):
    """Whether an invite link still works, before showing the form."""
    if not login_limiter.hit(f"ip:{client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitas tentativas. Espere um minuto.")
    if usable_invite(session, token) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, _BAD_INVITE)


@router.post(
    "/register", response_model=UserRead, status_code=status.HTTP_201_CREATED, dependencies=[PasswordTurn]
)
def register(body: InviteRegister, request: Request, response: Response, session: SessionDep):
    """Creates an admin from an invite link and logs them in. The invite is
    used up in the same transaction (spec §3)."""
    if not login_limiter.hit(f"ip:{client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitas tentativas. Espere um minuto.")
    email = body.email.strip().lower()
    if usable_invite(session, body.token) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, _BAD_INVITE)
    if session.exec(select(User).where(func.lower(User.email) == email)).first() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com esse e-mail. Use Entrar.")
    user = User(email=email, name=body.name.strip(), role=Role.admin, last_login_at=utcnow())
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Já existe uma conta com esse e-mail. Use Entrar."
        ) from exc
    if not claim_invite(session, body.token, user.id):
        session.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, _BAD_INVITE)
    set_password(session, user, body.password)
    start_session(session, user, request, response)
    session.commit()
    session.refresh(user)
    return user
