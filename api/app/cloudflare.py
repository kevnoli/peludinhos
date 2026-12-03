"""Durable cache purges for photos whose visibility changes (spec §9)."""

import json
import logging
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from sqlalchemy import delete
from sqlmodel import Session, col, select

from app.config import config
from app.db import engine
from app.media_lock import media_lock
from app.models.pending_purge import PendingPurge

log = logging.getLogger(__name__)


def enabled() -> bool:
    return bool(config.cloudflare_zone_id and config.cloudflare_api_token)


def queue(session: Session, path: str) -> None:
    if enabled():
        session.add(PendingPurge(prefix=f"/photos/{path}"))


def _send(prefixes: list[str]) -> None:
    hostname = urlsplit(config.public_base_url).hostname
    request = Request(
        f"https://api.cloudflare.com/client/v4/zones/{config.cloudflare_zone_id}/purge_cache",
        data=json.dumps({"prefixes": [f"{hostname}{prefix}" for prefix in prefixes]}).encode(),
        headers={
            "Authorization": f"Bearer {config.cloudflare_api_token}",
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=5) as response:
        if not json.load(response).get("success"):
            raise ValueError("Cloudflare did not accept the purge")


def drain() -> int:
    """Send one batch. Leave pending rows in place when Cloudflare is unavailable."""
    if not enabled():
        return 0
    with media_lock("cloudflare"):
        return _drain()


def _drain() -> int:
    # Wait for any in-progress publish to finish before issuing a purge.
    with Session(engine) as session:
        session.connection()
        with media_lock():
            rows = session.exec(select(PendingPurge).order_by(col(PendingPurge.created_at)).limit(100)).all()
            prefixes = sorted({row.prefix for row in rows})
            ids = [row.id for row in rows]
    if not ids:
        return 0
    try:
        _send(prefixes)
    except (OSError, ValueError):
        log.warning("Cloudflare purge failed; %s pending change(s) will be retried", len(ids))
        return 0
    # An edit that committed during the HTTP request has a different queue ID.
    with Session(engine) as session:
        session.exec(delete(PendingPurge).where(col(PendingPurge.id).in_(ids)))
        session.commit()
    return len(ids)
