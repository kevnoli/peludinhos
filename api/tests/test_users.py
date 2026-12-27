from sqlmodel import select

from app.auth import login_limiter, set_password
from app.models.user import AdminInvite, User
from tests.conftest import ADMIN_PASSWORD, make_client
from tests.helpers import new_animal

PW = {"current_password": ADMIN_PASSWORD}


def second_admin(session, email="ana@example.com", name="Ana") -> User:
    user = User(email=email, name=name)
    session.add(user)
    session.flush()
    set_password(session, user, "senha-da-ana")
    session.commit()
    session.refresh(user)
    return user


def login(email="ana@example.com", password="senha-da-ana"):
    c = make_client()
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    return c, r


def test_needs_admin(client):
    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/admin/audit").status_code == 401


def test_list_active_first(admin_client, session):
    ana = second_admin(session)
    ana.is_active = False
    session.add(ana)
    second_admin(session, email="caio@example.com", name="Caio")
    session.commit()
    names = [u["name"] for u in admin_client.get("/api/admin/users").json()]
    assert names == ["Bia", "Caio", "Ana"]


def test_invite_needs_the_password_and_works(admin_client, session):
    r = admin_client.post("/api/admin/users/invites", json={"current_password": "errada"})
    assert r.status_code == 400
    r = admin_client.post("/api/admin/users/invites", json=PW)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["created_by_name"] == "Bia"
    token = body["url"].rsplit("/convite/#", 1)[1]
    assert session.exec(select(AdminInvite)).one().token_hash != token
    pending = admin_client.get("/api/admin/users/invites").json()
    assert [i["id"] for i in pending] == [body["id"]]
    assert "url" not in pending[0]  # the link is shown only once
    assert make_client().post("/api/auth/check-invite", json={"token": token}).status_code == 204


def test_cancel_invite(admin_client):
    body = admin_client.post("/api/admin/users/invites", json=PW).json()
    token = body["url"].rsplit("#", 1)[1]
    assert admin_client.delete(f"/api/admin/users/invites/{body['id']}").status_code == 204
    assert admin_client.get("/api/admin/users/invites").json() == []
    assert make_client().post("/api/auth/check-invite", json={"token": token}).status_code == 404


def test_deactivate_ends_sessions_and_reactivate(admin_client, session):
    ana = second_admin(session)
    ana_client, r = login()
    assert r.status_code == 200
    url = f"/api/admin/users/{ana.id}"
    assert admin_client.post(f"{url}/deactivate", json={"current_password": "x"}).status_code == 400
    r = admin_client.post(f"{url}/deactivate", json=PW)
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert ana_client.get("/api/auth/me").status_code == 401
    assert login()[1].status_code == 401
    login_limiter.reset()  # every test client has the same IP
    r = admin_client.post(f"{url}/reactivate", json=PW)
    assert r.status_code == 200 and r.json()["is_active"] is True
    assert login()[1].status_code == 200
    actions = [(i["action"], i["label"]) for i in admin_client.get("/api/admin/audit").json()["items"]]
    assert actions[:2] == [("reactivate", "Ana"), ("deactivate", "Ana")]


def test_cant_deactivate_yourself(admin_client, admin):
    r = admin_client.post(f"/api/admin/users/{admin.id}/deactivate", json=PW)
    assert r.status_code == 409
    assert admin_client.get("/api/auth/me").status_code == 200


def test_deactivated_admin_cant_act(admin_client, admin, session):
    ana = second_admin(session)
    ana_client, response = login()
    assert response.status_code == 200
    admin_client.post(f"/api/admin/users/{ana.id}/deactivate", json=PW)
    r = ana_client.post(f"/api/admin/users/{admin.id}/deactivate", json={"current_password": "senha-da-ana"})
    assert r.status_code == 401
    session.refresh(admin)
    assert admin.is_active


def test_activity_lists_who_did_what(admin_client, admin, session):
    animal = new_animal(admin_client, name="Luna")
    admin_client.patch(f"/api/admin/animals/{animal['id']}", json={"description": "Outra."})
    page = admin_client.get("/api/admin/audit").json()
    latest = page["items"][0]
    assert latest["action"] == "update" and latest["entity"] == "animals"
    assert latest["changed"] == ["description"]
    assert latest["label"] == "Luna" and latest["animal_slug"] == animal["slug"]
    assert latest["user_name"] == "Bia"
    # Values are never in the log.
    assert "Outra." not in str(page)


def test_activity_pages_and_filters(admin_client, admin, session):
    for i in range(5):
        new_animal(admin_client, name=f"Bicho {i}")
    first = admin_client.get("/api/admin/audit?limit=3").json()
    assert len(first["items"]) == 3 and first["next"]
    seen = [i["id"] for i in first["items"]]
    cursor = first["next"]
    while cursor:
        page = admin_client.get("/api/admin/audit", params={"limit": 3, "before": cursor}).json()
        seen += [i["id"] for i in page["items"]]
        cursor = page["next"]
    assert len(seen) == len(set(seen)) >= 5
    ana = second_admin(session)
    assert admin_client.get(f"/api/admin/audit?user_id={ana.id}").json()["items"] == []
    mine = admin_client.get(f"/api/admin/audit?user_id={admin.id}").json()["items"]
    assert mine and all(i["user_name"] == "Bia" for i in mine)


def test_activity_names_follow_erasure(admin_client):
    r = admin_client.post("/api/admin/people", json={"full_name": "Fulana de Tal", "whatsapp": "77999990000"})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    assert admin_client.get("/api/admin/audit").json()["items"][0]["label"] == "Fulana de Tal"
    # A person with no history is deleted for real: the log keeps only the id.
    assert admin_client.delete(f"/api/admin/people/{pid}").status_code == 204
    labels = {i["label"] for i in admin_client.get("/api/admin/audit").json()["items"]}
    assert "Fulana de Tal" not in labels


def test_activity_by_day(admin_client, session):
    from datetime import datetime

    from app.models.audit import AuditLog
    from app.timeutil import TZ

    new_animal(admin_client, name="Luna")
    # 23:30 in Bahia on Dec 1 is already Dec 2 in UTC: it belongs to Dec 1.
    old = session.exec(select(AuditLog).where(AuditLog.entity == "animals")).one()
    old.created_at = datetime(2026, 12, 1, 23, 30, tzinfo=TZ)
    session.add(old)
    session.commit()
    ids = lambda q: [i["id"] for i in admin_client.get(f"/api/admin/audit?{q}").json()["items"]]  # noqa: E731
    assert str(old.id) in ids("since=2026-12-01&until=2026-12-01")
    assert str(old.id) in ids("until=9999-12-31")
    assert str(old.id) not in ids("since=2026-12-02")
    assert str(old.id) in ids("until=2026-12-01")
