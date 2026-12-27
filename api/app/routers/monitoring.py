"""Health check for the uptime monitor, and the tunnel that takes the web
app's error reports to GlitchTip (app.monitoring)."""

import json
import logging
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request as UrlRequest
from urllib.request import urlopen

from anyio import CapacityLimiter, move_on_after, to_thread
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlmodel import text

from app.auth import RateLimiter, client_ip
from app.config import config
from app.db import SessionDep

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])
log = logging.getLogger(__name__)

MAX_ENVELOPE_BYTES = 256 * 1024
envelope_limiter = RateLimiter(30)

# Reports are forwarded in a few threads of their own: with GlitchTip hung, they
# would otherwise hold the worker threads that every other request needs. A report
# that gets no thread within FORWARD_WAIT seconds is dropped.
FORWARD_WAIT = 2
forward_threads = CapacityLimiter(5)
# One warning when reports start being dropped, not one per report.
drop_log_limiter = RateLimiter(1)


@router.get("/health")
def health(session: SessionDep):
    """Up when the API answers and the database runs a query. The release (the
    public commit) lets a deploy check which version is serving.

    A database that is down answers 503 instead of raising: the monitors still
    see the failure, but a few seconds of restart (a deploy that recreates the
    db container) doesn't open an issue in GlitchTip. Returned, not raised as an
    HTTPException, which the Sentry SDK would report as an error."""
    try:
        session.connection().execute(text("SELECT 1")).one()
    except OperationalError as exc:
        log.warning("Health check: database unreachable: %s", exc.orig)
        return JSONResponse({"status": "db_down"}, status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
    return {"status": "ok", "release": config.release}


def _envelope_target(dsn: str) -> tuple[str, str]:
    """GlitchTip's envelope URL and auth header for a DSN
    (`https://KEY@HOST/PROJECT_ID`)."""
    parts = urlsplit(dsn)
    project = parts.path.rstrip("/").rsplit("/", 1)[-1]
    if not (parts.scheme and parts.hostname and parts.username and project.isdigit()):
        raise ValueError("invalid DSN")
    netloc = parts.hostname + (f":{parts.port}" if parts.port else "")
    url = f"{parts.scheme}://{netloc}/api/{project}/envelope/"
    return url, f"Sentry sentry_version=7, sentry_key={parts.username}, sentry_client=peludinhos-tunnel"


def _forward(url: str, auth: str, data: bytes) -> None:
    req = UrlRequest(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/x-sentry-envelope", "X-Sentry-Auth": auth},
    )
    try:
        urlopen(req, timeout=5).close()
    except (URLError, TimeoutError) as exc:
        log.warning("GlitchTip did not take an error report: %s", exc)


@router.post("/envelope", status_code=status.HTTP_204_NO_CONTENT)
async def envelope(request: Request):
    """The web app's Sentry `tunnel`. The browser's own DSN is a placeholder:
    the envelope always goes to PELUDINHOS_WEB_SENTRY_DSN, whatever it says."""
    if not config.web_sentry_dsn:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    if not envelope_limiter.hit(f"ip:{client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitos relatórios de erro.")
    body = await request.body()
    if len(body) > MAX_ENVELOPE_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Relatório grande demais.")
    first, _, rest = body.partition(b"\n")
    try:
        header = json.loads(first)
        if not isinstance(header, dict):
            raise ValueError
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Relatório inválido.") from None
    url, auth = _envelope_target(config.web_sentry_dsn)
    header["dsn"] = config.web_sentry_dsn
    data = json.dumps(header).encode() + b"\n" + rest
    # Only the wait can be cancelled: a report being sent always finishes.
    with move_on_after(FORWARD_WAIT) as wait:
        await to_thread.run_sync(_forward, url, auth, data, limiter=forward_threads)
    if wait.cancelled_caught and drop_log_limiter.hit("drop"):
        log.warning("GlitchTip is slow: dropping error reports")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
