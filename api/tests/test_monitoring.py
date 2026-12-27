import asyncio
import json
import threading
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.config import config
from app.db import get_session
from app.main import app
from app.routers import monitoring
from app.routers.monitoring import _envelope_target, envelope_limiter

WEB_DSN = "https://abc123@glitchtip.example.com/7"


@pytest.fixture(autouse=True)
def _reset_limiter():
    yield
    envelope_limiter.reset()
    monitoring.drop_log_limiter.reset()


def envelope(dsn: str = "https://public@peludinhos.invalid/1") -> bytes:
    header = json.dumps({"event_id": "a" * 32, "dsn": dsn})
    item = json.dumps({"type": "event"})
    return f'{header}\n{item}\n{{"message": "boom"}}\n'.encode()


def test_health(client):
    assert client.get("/api/monitoring/health").json() == {"status": "ok", "release": "dev"}


def test_health_with_the_database_down():
    class DownSession:
        def connection(self):
            raise OperationalError("SELECT 1", None, Exception("connection refused"))

    app.dependency_overrides[get_session] = DownSession
    try:
        r = TestClient(app).get("/api/monitoring/health")
    finally:
        del app.dependency_overrides[get_session]
    assert r.status_code == 503
    assert r.json() == {"status": "db_down"}


def test_envelope_target():
    assert _envelope_target(WEB_DSN) == (
        "https://glitchtip.example.com/api/7/envelope/",
        "Sentry sentry_version=7, sentry_key=abc123, sentry_client=peludinhos-tunnel",
    )
    assert _envelope_target("http://k@localhost:8001/3")[0] == "http://localhost:8001/api/3/envelope/"


def test_envelope_without_dsn_is_dropped(client):
    with patch("app.routers.monitoring._forward") as forward:
        r = client.post("/api/monitoring/envelope", content=envelope())
    assert r.status_code == 204
    forward.assert_not_called()


def test_envelope_needs_the_csrf_header(monkeypatch):
    monkeypatch.setattr(config, "web_sentry_dsn", WEB_DSN)
    bare = TestClient(app, base_url="https://testserver")
    assert bare.post("/api/monitoring/envelope", content=envelope()).status_code == 403


def test_envelope_goes_to_the_configured_project(client, monkeypatch):
    monkeypatch.setattr(config, "web_sentry_dsn", WEB_DSN)
    with patch("app.routers.monitoring._forward") as forward:
        r = client.post("/api/monitoring/envelope", content=envelope("https://x@evil.example/9"))
    assert r.status_code == 204
    url, auth, data = forward.call_args.args
    assert url == "https://glitchtip.example.com/api/7/envelope/"
    assert "sentry_key=abc123" in auth
    header, rest = data.split(b"\n", 1)
    assert json.loads(header)["dsn"] == WEB_DSN
    assert rest.startswith(b'{"type": "event"}')


def test_envelope_rejects_garbage_and_floods(client, monkeypatch):
    monkeypatch.setattr(config, "web_sentry_dsn", WEB_DSN)
    with patch("app.routers.monitoring._forward"):
        assert client.post("/api/monitoring/envelope", content=b"nope\n").status_code == 400
        big = envelope() + b"x" * 300_000
        assert client.post("/api/monitoring/envelope", content=big).status_code == 413
        codes = [client.post("/api/monitoring/envelope", content=envelope()).status_code for _ in range(40)]
    assert 429 in codes


def async_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="https://testserver",
        headers={"X-Requested-With": "fetch"},
    )


def test_hung_glitchtip_does_not_hold_up_the_api(monkeypatch):
    """More reports than AnyIO's 40 worker threads, none of them finishing."""
    monkeypatch.setattr(config, "web_sentry_dsn", WEB_DSN)
    monkeypatch.setattr(envelope_limiter, "limit", 1000)
    monkeypatch.setattr(monitoring, "FORWARD_WAIT", 0.2, raising=False)
    release = threading.Event()
    sent = []

    def hung(*_args):
        sent.append(1)
        release.wait(10)

    monkeypatch.setattr(monitoring, "_forward", hung)
    warnings = []
    monkeypatch.setattr(monitoring.log, "warning", warnings.append)

    async def scenario() -> list[int]:
        async with async_client() as client:
            reports = [
                asyncio.create_task(client.post("/api/monitoring/envelope", content=envelope()))
                for _ in range(45)
            ]
            try:
                await asyncio.sleep(0.1)
                async with asyncio.timeout(2):
                    health = await client.get("/api/monitoring/health")
                    # The reports that got no thread are dropped, not left waiting.
                    while sum(r.done() for r in reports) < 40:
                        await asyncio.sleep(0.01)
            finally:
                release.set()
            return [health.status_code, *(r.status_code for r in await asyncio.gather(*reports))]

    assert asyncio.run(scenario()) == [200] + [204] * 45
    assert len(sent) == 5
    assert warnings == ["GlitchTip is slow: dropping error reports"]


def test_a_burst_of_reports_arrives_in_full(monkeypatch):
    monkeypatch.setattr(config, "web_sentry_dsn", WEB_DSN)
    sent = []
    monkeypatch.setattr(monitoring, "_forward", lambda *args: sent.append(args))

    async def burst() -> list[int]:
        async with async_client() as client:
            posts = (client.post("/api/monitoring/envelope", content=envelope()) for _ in range(20))
            return [r.status_code for r in await asyncio.gather(*posts)]

    assert asyncio.run(burst()) == [204] * 20
    assert len(sent) == 20


def test_logs_go_out_from_warning_up(monkeypatch):
    """Warnings reach GlitchTip's Logs and errors open an issue; info stays local."""
    import logging

    import sentry_sdk

    from app import monitoring

    sent = []
    monkeypatch.setattr(monitoring.config, "sentry_dsn", "https://key@glitchtip.example.com/1")
    monkeypatch.setattr(sentry_sdk, "init", lambda **kwargs: sent.append(kwargs))
    monitoring.init_monitoring()
    [integration] = sent[0]["integrations"]
    assert integration._logs_handler.level == logging.WARNING
    assert integration._event_handler.level == logging.ERROR


def test_responses_carry_the_source_header(client):
    assert client.get("/api/monitoring/health").headers["X-Peludinhos-API"] == "1"
    # Refused by the CSRF check, before any route runs.
    assert TestClient(app).post("/api/auth/login").headers["X-Peludinhos-API"] == "1"


def test_unhandled_error_carries_the_source_header():
    class BrokenSession:
        def connection(self):
            raise RuntimeError("boom")

    app.dependency_overrides[get_session] = BrokenSession
    try:
        r = TestClient(app, raise_server_exceptions=False).get("/api/monitoring/health")
    finally:
        app.dependency_overrides.pop(get_session)
    assert r.status_code == 500
    assert r.headers["X-Peludinhos-API"] == "1"
