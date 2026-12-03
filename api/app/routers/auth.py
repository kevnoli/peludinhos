from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlmodel import func, select

from app.auth import (
    CurrentUser,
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
from app.models.user import LoginRequest, PasswordChange, User, UserRead
from app.timeutil import utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])

_BAD_LOGIN = "E-mail ou senha incorretos."


@router.post("/login", response_model=UserRead)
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


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: PasswordChange, user: CurrentUser, row: UserSessionDep, session: SessionDep):
    if not verify_password(password_identity(session, user), body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta.")
    set_password(session, user, body.new_password)
    end_sessions(session, user.id, keep=row)
    session.commit()
