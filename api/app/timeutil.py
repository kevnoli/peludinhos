from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Bahia")


def utcnow() -> datetime:
    return datetime.now(UTC)


def day_at_noon(day: date) -> datetime:
    """A day picked by the admin, stored at 12:00 America/Bahia so it never
    shifts to a neighbouring day when converted (spec §8)."""
    return datetime.combine(day, time(12), TZ)


def local_day(ts: datetime) -> date:
    return ts.astimezone(TZ).date()
