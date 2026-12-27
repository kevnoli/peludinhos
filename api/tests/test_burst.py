"""A burst of simultaneous requests must not lock up the API: see SessionDep in app.db."""

import asyncio

import httpx
import pytest
from sqlalchemy import QueuePool

from app.auth import COOKIE_NAME
from app.db import MAX_OVERFLOW, POOL_SIZE, engine
from app.main import app
from tests.helpers import new_animal

# AnyIO's default number of worker threads, which run the sync endpoints.
WORKER_THREADS = 40
BURST = POOL_SIZE + MAX_OVERFLOW + WORKER_THREADS + 20


@pytest.mark.parametrize("path", ["/api/animals", "/api/admin/animals"])
def test_burst_of_requests(path, admin_client, session, monkeypatch):
    new_animal(admin_client)
    session.close()  # gives back the connection of the admin fixture
    assert isinstance(engine.pool, QueuePool)
    # A locked up API fails here after 1 s instead of SQLAlchemy's 30 s.
    monkeypatch.setattr(engine.pool, "_timeout", 1)

    async def burst() -> list[int]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app, raise_app_exceptions=False),
            base_url="https://testserver",
            cookies={COOKIE_NAME: admin_client.cookies[COOKIE_NAME]},
        ) as client:
            responses = await asyncio.gather(*(client.get(path) for _ in range(BURST)))
        return [r.status_code for r in responses]

    assert asyncio.run(burst()) == [200] * BURST
    assert engine.pool.checkedout() == 0
