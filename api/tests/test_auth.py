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
    assert f"max-age={90 * 24 * 3600}" in cookie.lower()  # survives closing an installed PWA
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


def test_rate_limit_per_account(client, admin, monkeypatch):
    ips = iter(str(i) for i in range(6))
    monkeypatch.setattr("app.routers.auth.client_ip", lambda _: next(ips))
    for _ in range(5):
        assert (
            client.post(
                "/api/auth/login", json={"email": ADMIN_EMAIL, "password": "errada-errada"}
            ).status_code
            == 401
        )
    r = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 429


def test_logout_revokes_session(admin_client, session):
    assert admin_client.post("/api/auth/logout").status_code == 204
    assert admin_client.get("/api/auth/me").status_code == 401
    assert session.exec(select(UserSession)).all() == []


def test_password_change_ends_other_sessions(admin_client, admin):
    other = make_client()
    assert (
        other.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}).status_code
        == 200
    )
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
    from app.models.user import UserIdentity

    assert set(rows[0].diff) == {"changed"}
    assert set(rows[0].diff["changed"]) <= set(UserIdentity.model_fields)


def test_every_admin_route_requires_login(client, admin):
    """Each admin module builds its router with admin_router(); this catches one that doesn't."""
    from app.main import app

    paths = app.openapi()["paths"]
    admin_ops = [(m, p) for p, ops in paths.items() if p.startswith("/api/admin") for m in ops]
    assert len(admin_ops) > 20
    for method, path in admin_ops:
        url = path.replace("{", "").replace("}", "")
        url = "/".join(
            "00000000-0000-0000-0000-000000000000" if s.endswith("_id") else s for s in url.split("/")
        )
        r = client.request(method.upper(), url)
        assert r.status_code == 401, (method, path, r.status_code)
