from datetime import timedelta

from sqlmodel import select

from app.cli import main as cli
from app.invites import create_invite
from app.models.user import AdminInvite
from app.timeutil import utcnow
from tests.conftest import ADMIN_EMAIL, make_client


def new_token(session) -> str:
    token, _ = create_invite(session)
    session.commit()
    return token


def register(client, token, email="ana@example.com", name="Ana"):
    return client.post(
        "/api/auth/register", json={"token": token, "name": name, "email": email, "password": "senha-da-ana"}
    )


def test_cli_prints_a_link_that_works(capsys, session):
    assert cli(["invite"]) == 0
    link = capsys.readouterr().out.strip()
    assert "/convite/#" in link
    token = link.rsplit("#", 1)[1]
    assert session.exec(select(AdminInvite)).one().token_hash != token  # only the hash is kept
    assert make_client().post("/api/auth/check-invite", json={"token": token}).status_code == 204


def test_old_client_can_check_outstanding_invite(session):
    token = new_token(session)
    assert make_client().get(f"/api/auth/invites/{token}").status_code == 204


def test_register_creates_an_admin_logged_in(client, session):
    token = new_token(session)
    r = register(client, token, email="Ana@Example.com ")
    assert r.status_code == 201, r.text
    assert r.json()["email"] == "ana@example.com" and r.json()["role"] == "admin"
    assert client.get("/api/auth/me").json()["name"] == "Ana"
    assert client.get("/api/admin/people").status_code == 200
    other = make_client()
    r = other.post("/api/auth/login", json={"email": "ana@example.com", "password": "senha-da-ana"})
    assert r.status_code == 200


def test_invite_works_once(session):
    token = new_token(session)
    assert register(make_client(), token).status_code == 201
    assert make_client().post("/api/auth/check-invite", json={"token": token}).status_code == 404
    assert register(make_client(), token, email="outra@example.com").status_code == 404


def test_invite_expires(session):
    token, invite = create_invite(session)
    invite.expires_at = utcnow() - timedelta(seconds=1)
    session.commit()
    assert make_client().post("/api/auth/check-invite", json={"token": token}).status_code == 404
    assert register(make_client(), token).status_code == 404


def test_unknown_token_and_existing_email(session, admin):
    assert make_client().get("/api/auth/invites/nao-existe").status_code == 404
    token = new_token(session)
    assert register(make_client(), token, email=ADMIN_EMAIL).status_code == 409
    # The failed attempt didn't use up the invite.
    assert register(make_client(), token).status_code == 201


def test_register_needs_the_csrf_header(session):
    token = new_token(session)
    bare = make_client()
    del bare.headers["X-Requested-With"]
    assert register(bare, token).status_code == 403


def test_password_needs_8_characters(session):
    token = new_token(session)
    body = {"token": token, "name": "Ana", "email": "ana@example.com", "password": "1234567"}
    assert make_client().post("/api/auth/register", json=body).status_code == 422
    body["password"] = "12345678"
    assert make_client().post("/api/auth/register", json=body).status_code == 201
