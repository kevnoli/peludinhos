from tests.helpers import new_animal


def entry(client, animal_id, **kw):
    body = {"animal_id": animal_id, "occurred_at": "2026-11-25", "type": "update", "text": "Comendo bem"}
    body.update(kw)
    return client.post("/api/admin/timeline", json=body)


def test_status_changes_only_through_entries(admin_client, client):
    a = new_animal(admin_client)
    r = entry(admin_client, a["id"], type="vet", new_status="available")
    assert r.status_code == 201
    assert client.get("/api/animals/billi").json()["status"] == "available"
    assert entry(admin_client, a["id"], new_status="adopted").status_code == 422
    assert entry(admin_client, a["id"], new_status="in_foster").status_code == 422


def test_adopted_animal_leaves_only_by_death(admin_client, session):
    from app.models.animal import Animal

    a = new_animal(admin_client)
    row = session.get(Animal, a["id"])
    row.status = "adopted"  # isolate the timeline guard from the active adoption constraint
    session.add(row)
    session.commit()
    assert entry(admin_client, a["id"], new_status="available").status_code == 409
    assert entry(admin_client, a["id"], type="death", new_status="deceased").status_code == 201


def test_private_entries_and_last_entry_summary(admin_client, client):
    a = new_animal(admin_client)
    entry(admin_client, a["id"], occurred_at="2026-11-21", type="vet", text="Consulta")
    entry(admin_client, a["id"], occurred_at="2026-11-30", type="update", text="Só admin", is_public=False)
    pub = client.get("/api/animals/billi/timeline").json()
    assert [e["text"] for e in pub] == ["Consulta"]
    assert len(admin_client.get(f"/api/admin/animals/{a['id']}/timeline").json()) == 2
    # The summary ignores the private entry, even for the admin.
    assert client.get("/api/animals").json()[0]["last_entry"]["type"] == "vet"
    assert admin_client.get("/api/admin/animals").json()[0]["last_entry"]["type"] == "vet"


def test_same_day_entries_newest_first(admin_client, client):
    a = new_animal(admin_client)
    entry(admin_client, a["id"], text="primeira")
    entry(admin_client, a["id"], text="segunda")
    assert [e["text"] for e in client.get("/api/animals/billi/timeline").json()] == ["segunda", "primeira"]


def test_delete_and_restore_entry(admin_client, client):
    a = new_animal(admin_client)
    e = entry(admin_client, a["id"]).json()
    assert admin_client.delete(f"/api/admin/timeline/{e['id']}").status_code == 204
    assert client.get("/api/animals/billi/timeline").json() == []
    trash = admin_client.get("/api/admin/trash").json()
    assert [(t["entity"], t["id"]) for t in trash] == [("timeline", e["id"])]
    assert admin_client.post(f"/api/admin/timeline/{e['id']}/restore").status_code == 200
    assert len(client.get("/api/animals/billi/timeline").json()) == 1


def test_children_follow_the_animal(admin_client, client):
    a = new_animal(admin_client)
    lonely = entry(admin_client, a["id"], text="apagada antes").json()
    admin_client.delete(f"/api/admin/timeline/{lonely['id']}")
    e = entry(admin_client, a["id"]).json()
    admin_client.post("/api/admin/fundraisers", json={"type": "food", "title": "Ração", "animal_id": a["id"]})
    admin_client.delete(f"/api/admin/animals/{a['id']}")
    assert client.get("/api/fundraisers").json() == []
    # Children deleted with the animal aren't listed on their own; the earlier one is.
    assert {t["entity"] for t in admin_client.get("/api/admin/trash").json()} == {"animal", "timeline"}
    assert admin_client.post(f"/api/admin/timeline/{e['id']}/restore").status_code == 409
    admin_client.post(f"/api/admin/animals/{a['id']}/restore")
    assert [x["text"] for x in client.get("/api/animals/billi/timeline").json()] == ["Comendo bem"]
    assert len(client.get("/api/fundraisers").json()) == 1
