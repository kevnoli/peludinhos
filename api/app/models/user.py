import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import EmailStr
from sqlalchemy import String, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.models.mixins import TimestampMixin, ts_field, uuid_pk


class Role(StrEnum):
    admin = "admin"


class UserBase(SQLModel):
    email: str = Field(max_length=254)
    name: str = Field(max_length=120)


class User(UserBase, TimestampMixin, table=True):
    __tablename__ = "users"

    id: uuid.UUID = uuid_pk()
    email: str = Field(max_length=254, unique=True)  # stored lowercase
    role: Role = Field(default=Role.admin, sa_type=String(20))
    is_active: bool = True
    last_login_at: datetime | None = ts_field(default=None)


class UserRead(UserBase):
    id: uuid.UUID
    role: Role


class UserIdentity(TimestampMixin, table=True):
    """One login method of a user. v1 only has 'password' (subject = user id);
    'google' would fit without schema changes (spec §3)."""

    __tablename__ = "user_identities"
    __table_args__ = (UniqueConstraint("provider", "subject"),)

    id: uuid.UUID = uuid_pk()
    user_id: uuid.UUID = Field(foreign_key="users.id", ondelete="CASCADE", index=True)
    provider: str = Field(max_length=20)
    subject: str = Field(max_length=255)
    email: str | None = Field(default=None, max_length=254)
    password_hash: str | None = None
    last_used_at: datetime | None = ts_field(default=None)


class UserSession(TimestampMixin, table=True):
    """Server-side session; only the token's hash is stored."""

    __tablename__ = "sessions"

    id: uuid.UUID = uuid_pk()
    user_id: uuid.UUID = Field(foreign_key="users.id", ondelete="CASCADE", index=True)
    token_hash: str = Field(max_length=64, unique=True)
    expires_at: datetime = ts_field(nullable=False)
    last_used_at: datetime = ts_field(nullable=False)
    user_agent: str = Field(default="", max_length=400)
    ip: str = Field(default="", max_length=64)


class AdminInvite(TimestampMixin, table=True):
    """A single-use link to create an admin account; only the token's hash
    is stored. Made by `python -m app.cli invite` (an admin screen can reuse
    app.invites later)."""

    __tablename__ = "admin_invites"

    id: uuid.UUID = uuid_pk()
    token_hash: str = Field(max_length=64, unique=True)
    expires_at: datetime = ts_field(nullable=False)
    used_at: datetime | None = ts_field(default=None)
    used_by: uuid.UUID | None = Field(default=None, foreign_key="users.id", ondelete="SET NULL")


class InviteRegister(SQLModel):
    token: str = Field(max_length=100)
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)


class LoginRequest(SQLModel):
    email: EmailStr
    password: str = Field(max_length=200)


class PasswordChange(SQLModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(min_length=10, max_length=200)
