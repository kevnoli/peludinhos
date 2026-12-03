from sqlmodel import select

from app.auth import COOKIE_NAME
from app.cli import main as cli
from app.models.audit import AuditLog
from app.models.user import UserSession
from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, make_client


def test_login_sets_host_only_cookie_and_me_works(client, admin):
    r = client.post("/api/auth/login", json={"email": "ADMIN@example.com", "password": ADMIN_PASSWORD})
    assert r.status_code == 200
    assert r.json()["email"] == ADMIN_EMAIL
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE_NAME}=")
    for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert part.lower() in cookie.lower()
    assert "domain" not in cookie.lower()
    assert client.get("/api/auth/me").json()["name"] == "Bia"
    assert r.headers["cache-control"] == "no-store"


def test_wrong_password_and_unknown_user_look_the_same(client, admin):
    a = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "errada-errada"})
    b = client.post("/api/auth/login", json={"email": "ninguem@example.com", "password": "errada-errada"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_writes_need_the_custom_header(admin):
    c = make_client()
    del c.headers["X-Requested-With"]
    r = c.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 403


def test_rate_limit_per_account(client, admin):
    for _ in range(5):
        client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "errada-errada"})
    r = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 429


def test_logout_revokes_session(admin_client, session):
    assert admin_client.post("/api/auth/logout").status_code == 204
    assert admin_client.get("/api/auth/me").status_code == 401
    assert session.exec(select(UserSession)).all() == []


def test_password_change_ends_other_sessions(admin_client, admin):
    other = make_client()
    other.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    r = admin_client.post(
        "/api/auth/password", json={"current_password": ADMIN_PASSWORD, "new_password": "outra-senha-456"}
    )
    assert r.status_code == 204
    assert admin_client.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401
    fresh = make_client()
    assert (
        fresh.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "outra-senha-456"}).status_code
        == 200
    )


def test_deactivated_user_loses_session(admin_client, admin, session):
    admin.is_active = False
    session.add(admin)
    session.commit()
    assert admin_client.get("/api/auth/me").status_code == 401


def test_cli_create_admin_and_reset(client, session):
    assert (
        cli(["create-admin", "--email", "Ana@Example.com", "--name", "Ana", "--password", "primeira-senha"])
        == 0
    )
    assert cli(["create-admin", "--email", "ana@example.com", "--name", "Ana", "--password", "x" * 10]) == 1
    c = make_client()
    assert (
        c.post("/api/auth/login", json={"email": "ana@example.com", "password": "primeira-senha"}).status_code
        == 200
    )
    assert cli(["reset-password", "--email", "ana@example.com", "--password", "segunda-senha"]) == 0
    assert c.get("/api/auth/me").status_code == 401


def test_audit_log_has_field_names_only(admin, session):
    rows = session.exec(select(AuditLog).where(AuditLog.entity == "user_identities")).all()
    assert rows and rows[0].diff["changed"]
    assert "password_hash" in rows[0].diff["changed"]
    assert all(not isinstance(v, str) or v != ADMIN_PASSWORD for v in rows[0].diff.values())
