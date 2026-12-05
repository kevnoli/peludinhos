"""Importing this package registers every table on SQLModel.metadata."""

from app.models.adoption import Adoption
from app.models.animal import Animal
from app.models.audit import AuditLog
from app.models.bazaar import BazaarItem
from app.models.expense import Expense
from app.models.foster_stay import FosterStay
from app.models.fundraiser import Fundraiser
from app.models.pending_purge import PendingPurge
from app.models.person import Person
from app.models.photo import Photo
from app.models.private_file import PrivateFile
from app.models.settings import AppSettings
from app.models.timeline import TimelineEntry
from app.models.user import AdminInvite, User, UserIdentity, UserSession

__all__ = [
    "AdminInvite",
    "Adoption",
    "Animal",
    "AppSettings",
    "AuditLog",
    "BazaarItem",
    "Expense",
    "FosterStay",
    "Fundraiser",
    "PendingPurge",
    "Person",
    "Photo",
    "PrivateFile",
    "TimelineEntry",
    "User",
    "UserIdentity",
    "UserSession",
]
