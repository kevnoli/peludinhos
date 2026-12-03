"""Importing this package registers every table on SQLModel.metadata."""

from app.models.animal import Animal
from app.models.audit import AuditLog
from app.models.fundraiser import Fundraiser
from app.models.photo import Photo
from app.models.settings import AppSettings
from app.models.timeline import TimelineEntry
from app.models.user import User, UserIdentity, UserSession

__all__ = [
    "Animal",
    "AppSettings",
    "AuditLog",
    "Fundraiser",
    "Photo",
    "TimelineEntry",
    "User",
    "UserIdentity",
    "UserSession",
]
