"""Keeps the finished answers of the heaviest public reads in memory, only while
nothing changed in the database.

Every request first asks PostgreSQL for `pg_current_snapshot()`: which transactions
have finished. Two equal snapshots see exactly the same rows, so any commit, from
the app, the CLI, maintenance or psql, throws all the answers away, and the next
request rebuilds from the database. There is no list of tables to keep up to date.

- The snapshot is read before the data: an answer can be newer than its snapshot,
  never older.
- If the snapshot can't be read, requests go straight to the routes.
- This never caches for the browser: `/api` stays `Cache-Control: no-store`.
"""

import asyncio
import logging
import re

import psycopg
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.db import engine

log = logging.getLogger(__name__)

# Public GETs whose answer depends only on the path and the database: never on the
# user, the clock or a file. With a query string they aren't kept.
PATHS = re.compile(r"/api/(?:animals|fundraisers|bazaar|settings/public|reports(?:/[0-9]{4}-[0-9]{2})?)")
MAX_ANSWERS = 16
MAX_BYTES = 32 * 1024 * 1024  # all the answers together
CHECK_TIMEOUT = 3.0  # seconds

Answer = tuple[Message, bytes]  # the "http.response.start" message and the body
# By path. A task still running is a rebuild that other requests can wait for.
Answers = dict[str, asyncio.Task[Answer]]


class PublicCache:
    """ASGI middleware. All its state belongs to the event loop: no locks."""

    def __init__(self, app: ASGIApp):
        self.app = app
        # One connection of its own, outside the pool: requests waiting for a pooled
        # connection must not hold up the check, nor the other way round.
        self.conn: psycopg.AsyncConnection | None = None
        self.snapshot: str | None = None
        self.answers: Answers = {}
        self.last_check: asyncio.Task[Answers | None] | None = None
        self.next_check: asyncio.Task[Answers | None] | None = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "GET"
            or scope["query_string"]
            or not PATHS.fullmatch(scope["path"])
            or (answers := await self._current_answers()) is None
        ):
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        # Taken out and put back at the end: the first one is the least recently used.
        task = answers.pop(path, None) or asyncio.create_task(self._build(dict(scope), answers))
        answers[path] = task
        if len(answers) > MAX_ANSWERS:
            del answers[next(iter(answers))]
        # shield: a client that gives up doesn't cancel the rebuild for the others.
        start, body = await asyncio.shield(task)
        await send(start)
        await send({"type": "http.response.body", "body": body})

    async def _current_answers(self) -> Answers | None:
        """The answers valid now, or None if the database can't tell. Requests that
        arrive during a check share the next one: a check that started before a
        request could miss a change that request must see."""
        if self.next_check is None:
            self.next_check = self.last_check = asyncio.create_task(self._check(self.last_check))
        return await asyncio.shield(self.next_check)

    async def _check(self, previous: asyncio.Task | None) -> Answers | None:
        if previous is not None and not previous.done():
            await asyncio.wait([previous])
        self.next_check = None  # it starts now: later requests need another one
        read = asyncio.create_task(self._read_snapshot())
        # Not asyncio.timeout: psycopg takes seconds to cancel a query that hangs.
        await asyncio.wait([read], timeout=CHECK_TIMEOUT)
        try:
            if not read.done():
                read.cancel()
                raise TimeoutError("no answer from the database")
            snapshot = read.result()
        except Exception as exc:  # whatever it was, the routes still answer
            log.warning("Public cache: can't read the snapshot: %s", exc)
            self.conn = self.snapshot = None
            self.answers = {}
            return None
        if snapshot != self.snapshot:
            self.snapshot = snapshot
            self.answers = {}
        return self.answers

    async def _read_snapshot(self) -> str:
        if self.conn is None:
            # Snapshots only compare within one connection: after a crash or in
            # another database the same numbers can come back with other data.
            self.snapshot = None
            url = engine.url.set(drivername="postgresql").render_as_string(hide_password=False)
            self.conn = await psycopg.AsyncConnection.connect(url, autocommit=True)
        row = await (await self.conn.execute("SELECT pg_current_snapshot()::text")).fetchone()
        assert row is not None
        return row[0]

    async def _build(self, scope: Scope, answers: Answers) -> Answer:
        """Run the route as usual, but keep what it sends. Errors go to every
        request that waits and are never kept."""
        messages: list[Message] = []
        read = False

        async def receive() -> Message:
            nonlocal read
            if read:
                await asyncio.Future()  # this "client" never disconnects
            read = True
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: Message) -> None:
            messages.append(message)

        keep = False
        try:
            await self.app(scope, receive, send)
            start, *rest = messages
            body = b"".join(m.get("body", b"") for m in rest)
            size = len(body) + sum(len(t.result()[1]) for t in answers.values() if t.done())
            keep = start["status"] == 200 and size <= MAX_BYTES
            return start, body
        finally:
            if not keep:
                answers.pop(scope["path"], None)
