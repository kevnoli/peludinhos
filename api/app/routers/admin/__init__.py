"""Admin routes: one module per prefix under /api/admin. Every router is made
by admin_router(), which requires a session with role admin."""

from fastapi import APIRouter, Depends

from app.auth import require_role
from app.models.user import Role


def admin_router(prefix: str) -> APIRouter:
    return APIRouter(
        prefix=f"/api/admin{prefix}", tags=["admin"], dependencies=[Depends(require_role(Role.admin))]
    )
