"""Password hashes run one at a time: see PasswordTurn in app.auth."""

import asyncio
import threading

import httpx
from sqlalchemy import QueuePool

from app import auth
from app.auth import COOKIE_NAME, login_limiter
from app.db import engine
from app.invites import create_invite
from app.main import app
from tests.conftest import ADMIN_PASSWORD


class SlowHasher:
    """Counts the hashes running at once; none finishes before `release`."""

    def __init__(self):
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.running = self.peak = 0

    def _run(self):
        with self.lock:
            self.running += 1
            self.peak = max(self.peak, self.running)
        self.release.wait(5)
        with self.lock:
            self.running -= 1

    def verify(self, _hash, _password):
        self._run()
        return True

    def hash(self, _password):
        self._run()
        return "hash"

    def check_needs_rehash(self, _hash):
        return False


def test_one_hash_at_a_time_and_the_others_hold_no_connection(admin_client, session, monkeypatch):
    invites = [create_invite(session)[0] for _ in range(3)]
    session.commit()
    session.close()  # gives back the connection of the fixtures
    monkeypatch.setattr(login_limiter, "limit", 1000)
    hasher = SlowHasher()
    monkeypatch.setattr(auth, "hasher", hasher)
    current = {"current_password": ADMIN_PASSWORD}
    calls = [
        *(("login", {"email": f"p{i}@example.com", "password": "x"}, 401) for i in range(3)),
        *(
            ("register", {"token": t, "name": "Ana", "email": f"a{i}@example.com", "password": "x" * 8}, 201)
            for i, t in enumerate(invites)
        ),
        *(("password", {**current, "new_password": "y" * 8}, 204) for _ in range(3)),
        *(("../admin/users/invites", current, 201) for _ in range(3)),
    ]

    async def scenario() -> tuple[int, list[int]]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="https://testserver",
            headers={"X-Requested-With": "fetch"},
            cookies={COOKIE_NAME: admin_client.cookies[COOKIE_NAME]},
        ) as client:
            requests = [
                asyncio.create_task(
                    client.post(httpx.URL("https://testserver/api/auth/").join(path), json=body)
                )
                for path, body, _ in calls
            ]
            try:
                await asyncio.sleep(0.3)
                assert isinstance(engine.pool, QueuePool)
                connections = engine.pool.checkedout()
                assert (await client.get("/api/animals")).status_code == 200
            finally:
                hasher.release.set()
            return connections, [r.status_code for r in await asyncio.gather(*requests)]

    connections, codes = asyncio.run(scenario())
    assert codes == [status for *_, status in calls]
    assert hasher.peak == 1
    assert connections == 1
