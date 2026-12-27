from datetime import datetime

from tests.helpers import new_animal


def test_admin_required(client, admin):
    assert client.get("/api/admin/animals").status_code == 401
    assert client.post("/api/admin/animals", json={}).status_code == 401


def test_create_stores_day_at_noon_bahia_and_hides_private_fields(admin_client, client):
    a = new_animal(admin_client)
    assert a["slug"] == "billi"
    assert a["private_notes"] == "segredo"
    assert datetime.fromisoformat(a["rescued_at"]) == datetime.fromisoformat("2026-11-20T12:00:00-03:00")
    pub = client.get("/api/animals/billi").json()
    assert "private_notes" not in pub
    assert pub["traits"] == []


def test_slugs_stay_reserved_after_delete(admin_client, client):
    first = new_animal(admin_client, name="Luna")
    assert admin_client.delete(f"/api/admin/animals/{first['id']}").status_code == 204
    second = new_animal(admin_client, name="Luna")
    assert second["slug"] == "luna-2"
    assert new_animal(admin_client, name="Lúna!")["slug"] == "luna-3"
    assert client.get("/api/animals/luna").status_code == 404
    r = admin_client.post(f"/api/admin/animals/{first['id']}/restore")
    assert r.status_code == 200 and r.json()["slug"] == "luna"


def test_species_specific_fields(admin_client):
    r = admin_client.post(
        "/api/admin/animals",
        json={"name": "Mia", "sex": "female", "species": "cat", "size": "small", "rescued_at": "2026-11-01"},
    )
    assert r.status_code == 422
    cat = new_animal(admin_client, name="Mia", species="cat", fiv_felv="negative")
    assert cat["fiv_felv"] == "negative"
    assert admin_client.patch(f"/api/admin/animals/{cat['id']}", json={"species": "dog"}).status_code == 422


def test_flow_statuses_cant_be_set_directly(admin_client):
    r = admin_client.post(
        "/api/admin/animals",
        json={"name": "X", "sex": "male", "rescued_at": "2026-11-01", "status": "adopted"},
    )
    assert r.status_code == 422


def test_patch_partial(admin_client):
    a = new_animal(admin_client)
    r = admin_client.patch(
        f"/api/admin/animals/{a['id']}", json={"current_location": "Clínica", "traits": ["castrado"]}
    )
    assert r.status_code == 200
    assert r.json()["current_location"] == "Clínica"
    assert r.json()["traits"] == ["Castrado"]
    assert r.json()["name"] == "Billi"


def test_traits_are_free_text(admin_client, client):
    a = new_animal(admin_client)
    url = f"/api/admin/animals/{a['id']}"
    r = admin_client.patch(
        url, json={"traits": [" dócil ", "castrada", "Dócil", "", "medrosa  com   homens"]}
    )
    assert r.status_code == 200
    assert client.get("/api/animals/billi").json()["traits"] == ["Dócil", "Castrada", "Medrosa com homens"]
    assert admin_client.patch(url, json={"traits": ["x" * 41]}).status_code == 422
    assert admin_client.patch(url, json={"traits": [f"t{i}" for i in range(16)]}).status_code == 422
    assert admin_client.patch(url, json={"traits": None}).json()["traits"] == []


def test_species_filter(admin_client, client):
    new_animal(admin_client)
    new_animal(admin_client, name="Mia", species="cat")
    assert [a["name"] for a in client.get("/api/animals?species=cat").json()] == ["Mia"]
    assert len(client.get("/api/animals").json()) == 2


def test_null_patch_rejected_only_for_required_columns(admin_client):
    animal = new_animal(admin_client)
    url = f"/api/admin/animals/{animal['id']}"
    assert admin_client.patch(url, json={"name": None}).status_code == 422
    assert admin_client.patch(url, json={"size": None}).json()["name"] == animal["name"]
