"""The public answers kept in memory (app.public_cache) must always be the ones the
database would give now."""

import asyncio

import psycopg
import pytest
from sqlalchemy import event
from sqlmodel import text

from app import public_cache, queries
from app.cli import main as cli
from app.db import engine
from app.maintenance import nightly
from app.public_cache import PATHS, PublicCache
from tests.helpers import adopt, foster, image_bytes, new_animal, new_person, upload

CACHED = [
    "/api/animals",
    "/api/fundraisers",
    "/api/bazaar",
    "/api/settings/public",
    "/api/reports",
    "/api/reports/2026-12",
]
SETTINGS = {
    "pix_key": "pix@example.com",
    "pix_holder": "Ana",
    "pix_city": "Cidade",
    "adoption_contact_name": "Ana",
    "adoption_contact_phone": "(77) 99999-0000",
    "bazar_whatsapp": "",
    "instagram": "@exemplo",
    "group_link": "",
}


@pytest.fixture
def statements():
    """The SQL the routes run. A kept answer runs none: the check has its own connection."""
    seen: list[str] = []

    def record(_conn, _cursor, statement, *_):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    yield seen
    event.remove(engine, "before_cursor_execute", record)


@pytest.fixture
def public(client, statements):
    """All the public answers as one text, after checking each one against its route."""

    def read() -> str:
        out = []
        for path in CACHED:
            kept = client.get(path)
            fresh = client.get(f"{path}?fresh")  # a query string skips the cache
            assert kept.status_code == fresh.status_code == 200
            assert kept.json() == fresh.json(), path
            assert kept.headers == fresh.headers
            assert kept.headers["cache-control"] == "no-store"
            out.append(kept.text)
        # Warm for the next write: without this the test could pass with no cache.
        # More than one try, because PostgreSQL's autovacuum also commits.
        for _ in range(5):
            statements.clear()
            assert [client.get(path).text for path in CACHED] == out
            if not statements:
                break
        assert not statements
        return "\n".join(out)

    client.get("/api/settings/public")  # the first read ever creates the row
    read()
    return read


def test_every_write_shows_at_the_next_read(admin_client, public, session):
    def write(method: str, url: str, shows: str = "", hides: str = "", **body) -> dict:
        r = admin_client.request(method, f"/api/admin/{url}", json=body or None)
        assert r.status_code < 300, r.text
        now = public()
        assert shows in now
        assert not hides or hides not in now
        return r.json() if r.content else {}

    def way_out(table: str, row: dict, mark: str, shown_again: str | None = None) -> None:
        """Delete, restore, delete, restore from the command line."""
        assert mark in public()
        write("DELETE", f"{table}/{row['id']}", hides=mark)
        write("POST", f"{table}/{row['id']}/restore", shows=mark)
        write("DELETE", f"{table}/{row['id']}", hides=mark)
        if table != "bazaar":
            assert cli(["restore", table, row["id"]]) == 0
            assert mark in public()

    animal = new_animal(admin_client, name="Billi")
    assert "Billi" in public()
    write("PATCH", f"animals/{animal['id']}", "Outro texto", "dócil", description="Outro texto")

    photo = upload(admin_client, animal["id"], data=image_bytes(size=(100, 100)))
    write("PATCH", f"photos/{photo['id']}", "Legenda nova", caption="Legenda nova")
    way_out("photos", photo, photo["url"])

    entry = write(
        "POST", "timeline", '"vet"', animal_id=animal["id"], type="vet", occurred_at="2026-12-01", text="x"
    )
    write("PATCH", f"timeline/{entry['id']}", hides='"vet"', is_public=False)
    write("PATCH", f"timeline/{entry['id']}", '"vet"', is_public=True)
    way_out("timeline", entry, '"vet"')

    request = write(
        "POST",
        "fundraisers",
        "Cirurgia",
        type="vaquinha",
        title="Cirurgia",
        goal_cents=6000,
        animal_id=animal["id"],
        raffle={"number_count": 10, "price_cents": 100, "prizes": [{"name": "Cesta"}]},
    )
    write("PUT", f"fundraisers/{request['id']}/raffle/sales", '"missing_cents":5900', numbers=[7])
    way_out("fundraisers", request, "Cirurgia")

    receipt = admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "receipt"},
        files={"file": ("x.jpg", image_bytes(size=(100, 100)), "image/jpeg")},
    ).json()
    path = receipt["id"]
    expense = write(
        "POST",
        "expenses",
        "Consulta",
        path,
        category="vet",
        amount_cents=1234,
        description="Consulta",
        spent_at="2026-12-10",
        animal_id=animal["id"],
        fundraiser_id=request["id"],
        receipt_photo_id=receipt["id"],
    )
    write("PATCH", f"expenses/{expense['id']}", path, receipt_public=True)
    write("PATCH", f"expenses/{expense['id']}", hides=path, receipt_public=False)
    write("POST", f"fundraisers/{request['id']}/close", '"closed"')
    way_out("expenses", expense, "Consulta")

    item = write("POST", "bazaar", "Coleira", name="Coleira", price_cents=500)
    write("PATCH", f"bazaar/{item['id']}", '"reserved"', status="reserved")
    way_out("bazaar", item, "Coleira")
    write("POST", f"bazaar/{item['id']}/restore", "Coleira")
    write("PATCH", f"bazaar/{item['id']}", hides="Coleira", status="sold")

    write("PUT", "settings", "Cidade", **SETTINGS)

    # People never show up; what their adoptions and stays do to the animal does.
    person = new_person(admin_client, name="Pessoa Teste", adopter=True)
    foster(admin_client, animal["id"], person["id"], "2026-12-02")
    assert '"in_foster"' in public()
    adoption = adopt(admin_client, animal["id"], person["id"], "2026-12-03").json()
    assert '"adopted"' in public()
    write("POST", f"people/{person['id']}/anonymize", hides="Pessoa Teste")
    write("DELETE", f"adoptions/{adoption['id']}", '"available"', '"adopted"', status="available")

    # Deleting the animal hides it everywhere; the trash is emptied 30 days later.
    way_out("animals", animal, "Billi")
    write("DELETE", f"animals/{animal['id']}", hides="Billi")
    for table in ("animals", "photos", "timeline"):
        session.exec(text(f"UPDATE {table} SET deleted_at = deleted_at - interval '31 days'"))
    session.commit()
    assert nightly()[1]
    assert "Billi" not in public()


def test_writes_from_outside_the_app(admin_client, public):
    new_animal(admin_client, name="Billi")
    with psycopg.connect(
        engine.url.set(drivername="postgresql").render_as_string(hide_password=False)
    ) as conn:
        for sql, there in (
            ("UPDATE animals SET name = 'Fora'", True),
            ("DELETE FROM animals", False),
            ("INSERT INTO bazaar_items (id, slug, name, description, details, status, created_at, updated_at)"
             " VALUES (gen_random_uuid(), 'fora', 'Fora', '', '', 'available', now(), now())", True),
            ("TRUNCATE animals, bazaar_items CASCADE", False),
        ):  # fmt: skip
            before = public()
            conn.execute(sql)
            if not sql.startswith("TRUNCATE"):  # it locks the table until the commit
                assert public() == before
            conn.commit()
            assert ("Fora" in public()) is there
        before = public()
        conn.execute("INSERT INTO settings SELECT * FROM settings WHERE false")
        conn.execute("UPDATE settings SET pix_city = 'Desfeita'")
        conn.rollback()
        assert public() == before


def test_a_new_connection_starts_over(admin_client, client, public, session):
    """After a crash or a restore the snapshot numbers may repeat with other data."""
    public()
    session.exec(
        text(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
            " WHERE query LIKE 'SELECT pg_current_snapshot%' AND pid != pg_backend_pid()"
        )
    )
    session.commit()
    assert client.get("/api/animals").status_code == 200  # straight from the route
    public()


def test_only_the_listed_public_reads_are_kept(admin_client, client, statements):
    animal = new_animal(admin_client)
    for path in (
        "/api/animals?species=dog",
        "/api/animals/billi",
        "/api/admin/animals",
        "/api/auth/me",
        f"/api/animals/{animal['slug']}/timeline",
        "/api/reports/2026-13",
        "/api/reports/0000-01",
        "/api/fundraisers?animal=nada",
    ):
        for _ in range(2):
            statements.clear()
            r = admin_client.get(path)
            assert statements or r.status_code == 422, path
    assert client.get("/api/reports/0000-01").status_code == 422
    assert client.head("/api/animals").status_code == 405
    assert client.get("/api/admin/animals").status_code == 401


def test_kept_answers_do_not_depend_on_the_clock(admin_client, client, statements, monkeypatch):
    """A route added to PATHS must be a function of the database alone."""

    def no_clock(*_args, **_kwargs):
        raise AssertionError("a kept answer can't depend on the time")

    class Frozen(queries.datetime):
        now = utcnow = today = no_clock

    animal = new_animal(admin_client)
    adopt(admin_client, animal["id"], new_person(admin_client, adopter=True)["id"])
    client.get("/api/settings/public")
    statements.clear()
    monkeypatch.setattr(queries, "datetime", Frozen)
    monkeypatch.setattr("app.timeutil.utcnow", no_clock)
    for path in CACHED:
        assert PATHS.fullmatch(path)
        assert client.get(f"{path}?fresh").status_code == 200
    sql = "\n".join(statements).lower()
    assert "from animals" in sql
    for word in ("now()", "current_date", "current_time", "clock_timestamp", "statement_timestamp", "random"):
        assert word not in sql


# --- several requests at once, around a route that can be held -------------------


class Route:
    """An ASGI app that reads a value and answers when told to."""

    def __init__(self):
        self.value = "antes"
        self.calls = 0
        self.started = asyncio.Event()
        self.go = asyncio.Event()
        self.error: Exception | None = None

    async def __call__(self, scope, receive, send):
        self.calls += 1
        body = self.value.encode()
        self.started.set()
        await self.go.wait()
        if self.error:
            raise self.error
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": body})


async def get(app, path="/api/animals", query=b"") -> str:
    sent = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.disconnect"}

    scope = {"type": "http", "method": "GET", "path": path, "query_string": query, "headers": []}
    await app(scope, receive, send)
    return sent[1]["body"].decode()


def commit_something() -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE settings SET pix_city = 'x' WHERE false"))
        conn.execute(text("SELECT pg_current_xact_id()"))


def run(test) -> None:
    async def main():
        route = Route()
        cache = PublicCache(route)
        try:
            await asyncio.wait_for(test(route, cache), 20)
        finally:
            if cache.conn:
                await cache.conn.close()

    asyncio.run(main())


def test_a_write_during_a_rebuild_is_not_missed():
    async def test(route, cache):
        early = asyncio.create_task(get(cache))
        await route.started.wait()  # it has read the old value
        route.value = "depois"
        commit_something()
        late = asyncio.create_task(get(cache))
        while route.calls < 2:
            await asyncio.sleep(0.01)
        route.go.set()
        assert await late == "depois"  # not the rebuild that started before the commit
        assert await early == "antes"  # it was already on its way, like any slow request
        assert await get(cache) == "depois"
        assert route.calls == 2

    run(test)


def test_requests_share_a_rebuild_even_if_the_first_one_leaves():
    async def test(route, cache):
        requests = [asyncio.create_task(get(cache)) for _ in range(30)]
        await route.started.wait()
        for request in requests[:10]:
            request.cancel()
        await asyncio.sleep(0)
        route.go.set()
        assert await asyncio.gather(*requests[10:]) == ["antes"] * 20
        assert route.calls == 1

    run(test)


def test_an_error_in_a_rebuild_is_not_kept():
    async def test(route, cache):
        route.go.set()
        route.error = RuntimeError("falhou")
        results = await asyncio.gather(*(get(cache) for _ in range(5)), return_exceptions=True)
        assert all(isinstance(r, RuntimeError) for r in results)
        route.error = None
        assert await get(cache) == "antes"

    run(test)


@pytest.mark.parametrize("problem", ["error", "hangs"])
def test_without_the_snapshot_requests_go_to_the_route(problem, monkeypatch):
    async def broken(_self):
        if problem == "error":
            raise psycopg.OperationalError("sem banco")
        await asyncio.Future()

    async def test(route, cache):
        route.go.set()
        assert await get(cache) == "antes"
        route.value = "depois"
        with monkeypatch.context() as m:
            m.setattr(PublicCache, "_read_snapshot", broken)
            m.setattr(public_cache, "CHECK_TIMEOUT", 0.05)
            assert await asyncio.gather(get(cache), get(cache)) == ["depois"] * 2
            assert route.calls == 3
        assert await get(cache) == await get(cache) == "depois"
        assert route.calls == 4

    run(test)


def test_each_worker_checks_for_itself():
    async def test(route, cache):
        route.go.set()
        other = PublicCache(route)
        assert await get(cache) == await get(other) == "antes"
        route.value = "depois"
        commit_something()
        assert await get(other) == await get(cache) == "depois"
        assert other.conn
        await other.conn.close()

    run(test)


def test_memory_is_bounded(monkeypatch):
    async def test(route, cache):
        route.go.set()
        for year in range(1000, 1050):
            await get(cache, f"/api/reports/{year}-01")
            await get(cache)  # in use, so the others leave first
            await get(cache, query=b"x=%d" % year)
        assert len(cache.answers) == public_cache.MAX_ANSWERS
        assert "/api/animals" in cache.answers
        assert route.calls == 50 + 1 + 50

        monkeypatch.setattr(public_cache, "MAX_BYTES", 100)
        commit_something()
        route.value = "x" * 60
        assert await get(cache) == route.value
        assert await get(cache, "/api/bazaar") == route.value  # answered, not kept
        assert list(cache.answers) == ["/api/animals"]

    run(test)
