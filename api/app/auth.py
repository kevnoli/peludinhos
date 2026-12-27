"""Passwords (argon2id), server-side sessions, the login rate limit and the
role dependency (spec §3)."""

import contextlib
import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, Response, status
from sqlmodel import Session, col, delete, select

from app.config import config
from app.db import SessionDep
from app.models.user import Role, User, UserIdentity, UserSession
from app.timeutil import utcnow

hasher = PasswordHasher()  # argon2id with the library's current defaults
_DUMMY_HASH = hasher.hash("not-a-real-password")

COOKIE_NAME = "__Host-session" if config.cookie_secure else "session"
IDLE_TIMEOUT = timedelta(days=30)
MAX_AGE = timedelta(days=90)
# Don't write last_used_at on every request.
_TOUCH_EVERY = timedelta(hours=1)


async def _password_turn() -> AsyncIterator[None]:
    yield


# Each argon2 hash takes 64 MiB, so routes that check or set a password run one at
# a time; the others wait in the event loop. Always the route's first dependency:
# a request waiting here must not hold a database connection, which the one whose
# turn it is needs.
PasswordTurn = Depends(_password_turn, scope="function", max_concurrency=1)


def verify_password(identity: UserIdentity | None, password: str) -> bool:
    """Constant-ish time: always runs one argon2 verify. Rehashes when the
    parameters changed."""
    if identity is None or not identity.password_hash:
        with contextlib.suppress(VerificationError):
            hasher.verify(_DUMMY_HASH, password)
        return False
    try:
        hasher.verify(identity.password_hash, password)
    except (VerificationError, InvalidHashError):
        return False
    if hasher.check_needs_rehash(identity.password_hash):
        identity.password_hash = hasher.hash(password)
    return True


def password_identity(session: Session, user: User) -> UserIdentity | None:
    return session.exec(
        select(UserIdentity).where(UserIdentity.provider == "password", UserIdentity.subject == str(user.id))
    ).first()


def set_password(session: Session, user: User, password: str) -> None:
    identity = password_identity(session, user)
    if identity is None:
        identity = UserIdentity(user_id=user.id, provider="password", subject=str(user.id), email=user.email)
    identity.password_hash = hasher.hash(password)
    session.add(identity)


def end_sessions(session: Session, user_id, *, keep: UserSession | None = None) -> None:
    stmt = delete(UserSession).where(col(UserSession.user_id) == user_id)
    if keep is not None:
        stmt = stmt.where(col(UserSession.id) != keep.id)
    session.exec(stmt)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(session: Session, user: User, request: Request, response: Response) -> UserSession:
    token = secrets.token_urlsafe(32)
    now = utcnow()
    row = UserSession(
        user_id=user.id,
        token_hash=token_hash(token),
        last_used_at=now,
        expires_at=now + IDLE_TIMEOUT,
        user_agent=(request.headers.get("user-agent") or "")[:400],
        ip=client_ip(request),
    )
    session.add(row)
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(MAX_AGE.total_seconds()),
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        path="/",
    )
    return row


def clear_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", secure=config.cookie_secure, httponly=True, samesite="lax")


def client_ip(request: Request) -> str:
    # uvicorn's --forwarded-allow-ips (nginx only) already resolved the chain (spec §9).
    return request.client.host if request.client else ""


def _current_session(request: Request, session: Session) -> UserSession | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    row = session.exec(select(UserSession).where(UserSession.token_hash == token_hash(token))).first()
    if row is None:
        return None
    now = utcnow()
    if now >= row.expires_at or now >= row.created_at + MAX_AGE:
        session.delete(row)
        session.commit()
        return None
    user = session.get(User, row.user_id)
    if user is None or not user.is_active:
        end_sessions(session, row.user_id)
        session.commit()
        return None
    if now - row.last_used_at >= _TOUCH_EVERY:
        row.last_used_at = now
        row.expires_at = min(now + IDLE_TIMEOUT, row.created_at + MAX_AGE)
        session.add(row)
        session.commit()
    return row


def get_user_session(request: Request, session: SessionDep) -> UserSession:
    row = _current_session(request, session)
    if row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar.")
    session.info["user_id"] = row.user_id
    return row


UserSessionDep = Annotated[UserSession, Depends(get_user_session)]


def get_current_user(row: UserSessionDep, session: SessionDep) -> User:
    user = session.get(User, row.user_id)
    assert user is not None
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role):
    def dependency(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Sem permissão.")
        return user

    return dependency


AdminUser = Annotated[User, Depends(require_role(Role.admin))]


class RateLimiter:
    """In-memory sliding window. Enough for the single uvicorn worker of v1."""

    def __init__(self, limit: int, window: float = 60.0):
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._next_cleanup = 0.0

    def hit(self, *keys: str) -> bool:
        """Record an attempt for every key; False if any key is over the limit."""
        now = time.monotonic()
        allowed = True
        with self._lock:
            if now >= self._next_cleanup:
                self._hits = defaultdict(
                    deque, {k: v for k, v in self._hits.items() if v and now - v[-1] <= self.window}
                )
                self._next_cleanup = now + self.window
            for key in keys:
                hits = self._hits[key]
                while hits and now - hits[0] > self.window:
                    hits.popleft()
                if len(hits) >= self.limit:
                    allowed = False
                hits.append(now)
        return allowed

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


login_limiter = RateLimiter(config.login_attempts_per_minute)
