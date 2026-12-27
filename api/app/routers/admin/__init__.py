"""Admin routes: one module per prefix under /api/admin. Every router is made
by admin_router(), which requires a session with role admin."""

from fastapi import APIRouter, Depends, params

from app.auth import require_role
from app.models.user import Role


def admin_router(prefix: str, *before_login: params.Depends) -> APIRouter:
    """`before_login` dependencies run before the session is checked."""
    return APIRouter(
        prefix=f"/api/admin{prefix}",
        tags=["admin"],
        dependencies=[*before_login, Depends(require_role(Role.admin))],
    )
