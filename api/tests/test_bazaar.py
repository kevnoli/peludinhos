import uuid
from datetime import timedelta

from sqlmodel import select

from app.cli import main as cli
from app.db import INCLUDE_DELETED
from app.models.bazaar import BazaarItem
from app.models.photo import Photo
from app.timeutil import utcnow
from tests.helpers import image_bytes, new_animal, upload


def new_item(client, **overrides) -> dict:
    body = {"name": "Coleira de couro", "price_cents": 2500, "details": "Tamanho M, pouco uso"}
    body.update(overrides)
    r = client.post("/api/admin/bazaar", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def upload_item_photo(client, item_id, data=None):
    return client.post(
        "/api/admin/photos",
        data={"owner_kind": "bazaar", "bazaar_item_id": item_id},
        files={"file": ("x.jpg", data or image_bytes(size=(200, 150)), "image/jpeg")},
    )


def test_admin_required(client, admin):
    assert client.get("/api/admin/bazaar").status_code == 401
    assert client.post("/api/admin/bazaar", json={"name": "x"}).status_code == 401


def test_create_list_and_price_a_combinar(admin_client, client):
    first = new_item(admin_client)
    second = new_item(admin_client, name="Caminha", price_cents=None)
    assert first["slug"] == "coleira-de-couro" and first["status"] == "available"
    assert second["price_cents"] is None
    listed = client.get("/api/bazaar").json()
    assert [i["id"] for i in listed] == [second["id"], first["id"]]  # newest first
    assert client.get("/api/bazaar/coleira-de-couro").json()["details"] == "Tamanho M, pouco uso"
    # Setting a price back to "a combinar" is an explicit null.
    r = admin_client.patch(f"/api/admin/bazaar/{first['id']}", json={"price_cents": None})
    assert r.json()["price_cents"] is None
    assert admin_client.post("/api/admin/bazaar", json={"name": "x", "price_cents": 0}).status_code == 422


def test_sold_leaves_the_list_but_the_link_keeps_working(admin_client, client):
    item = new_item(admin_client)
    url = f"/api/admin/bazaar/{item['id']}"
    reserved = admin_client.patch(url, json={"status": "reserved"}).json()
    assert reserved["status"] == "reserved" and reserved["sold_at"] is None
    assert [i["status"] for i in client.get("/api/bazaar").json()] == ["reserved"]
    sold = admin_client.patch(url, json={"status": "sold"}).json()
    assert sold["sold_at"] is not None
    assert client.get("/api/bazaar").json() == []
    assert client.get(f"/api/bazaar/{item['slug']}").json()["status"] == "sold"
    assert [i["id"] for i in admin_client.get("/api/admin/bazaar").json()] == [item["id"]]
    back = admin_client.patch(url, json={"status": "available"}).json()
    assert back["sold_at"] is None


def test_rename_keeps_the_slug_and_slugs_stay_reserved(admin_client, client):
    item = new_item(admin_client)
    renamed = admin_client.patch(f"/api/admin/bazaar/{item['id']}", json={"name": "Coleira marrom"}).json()
    assert renamed["slug"] == "coleira-de-couro"
    assert admin_client.delete(f"/api/admin/bazaar/{item['id']}").status_code == 204
    assert client.get("/api/bazaar/coleira-de-couro").status_code == 404
    assert new_item(admin_client)["slug"] == "coleira-de-couro-2"
    assert new_item(admin_client, name="!!!")["slug"] == "item"


def test_photos_gallery_cover_and_limit(admin_client, client, media_dir):
    item = new_item(admin_client)
    photos = []
    for _ in range(5):
        r = upload_item_photo(admin_client, item["id"])
        assert r.status_code == 201, r.text
        photos.append(r.json())
    assert [p["is_cover"] for p in photos] == [True, False, False, False, False]
    assert [p["position"] for p in photos] == [0, 1, 2, 3, 4]
    too_many = upload_item_photo(admin_client, item["id"])
    assert too_many.status_code == 422 and "5 fotos" in too_many.json()["detail"]

    admin_client.patch(f"/api/admin/photos/{photos[2]['id']}", json={"is_cover": True})
    pub = client.get(f"/api/bazaar/{item['slug']}").json()
    assert pub["cover"]["id"] == photos[2]["id"]
    assert [p["id"] for p in pub["photos"]] == [p["id"] for p in photos]

    assert admin_client.delete(f"/api/admin/photos/{photos[2]['id']}").status_code == 204
    pub = client.get(f"/api/bazaar/{item['slug']}").json()
    assert pub["cover"]["id"] == photos[0]["id"] and len(pub["photos"]) == 4
    # An animal's photo can't be attached to an item and vice versa.
    animal = new_animal(admin_client)
    wrong = admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "animal", "animal_id": animal["id"], "bazaar_item_id": item["id"]},
        files={"file": ("x.jpg", image_bytes(size=(50, 50)), "image/jpeg")},
    )
    assert wrong.status_code == 422
    missing = admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "bazaar"},
        files={"file": ("x.jpg", image_bytes(size=(50, 50)), "image/jpeg")},
    )
    assert missing.status_code == 422
    # Animal galleries are unaffected.
    assert upload(admin_client, animal["id"])["is_cover"] is True


def test_delete_takes_photos_to_the_trash_and_restore_brings_them_back(admin_client, client, media_dir):
    item = new_item(admin_client)
    photo = upload_item_photo(admin_client, item["id"]).json()
    path = photo["url"].removeprefix("/photos/").removesuffix(".webp")
    assert admin_client.delete(f"/api/admin/bazaar/{item['id']}").status_code == 204
    assert not list((media_dir / "public").glob(f"{path}*"))
    trash = admin_client.get("/api/admin/trash").json()
    assert [(t["entity"], t["id"]) for t in trash] == [("bazaar", item["id"])]  # photo went with it
    assert admin_client.post(f"/api/admin/photos/{photo['id']}/restore").status_code == 409
    restored = admin_client.post(f"/api/admin/bazaar/{item['id']}/restore")
    assert restored.status_code == 200
    assert restored.json()["cover"]["id"] == photo["id"]
    assert len(list((media_dir / "public").glob(f"{path}*"))) == 3


def test_maintenance_keeps_a_tombstone(admin_client, client, session, media_dir):
    item = new_item(admin_client, description="descrição antiga")
    photo = upload_item_photo(admin_client, item["id"]).json()
    admin_client.delete(f"/api/admin/bazaar/{item['id']}")
    old = utcnow() - timedelta(days=31)
    options = {"execution_options": INCLUDE_DELETED}
    row = session.get_one(BazaarItem, uuid.UUID(item["id"]), **options)
    row.deleted_at = old
    session.get_one(Photo, uuid.UUID(photo["id"]), **options).deleted_at = old
    session.commit()

    assert cli(["maintenance"]) == 0
    session.refresh(row)
    assert row.purged_at is not None and row.description == "" and row.name == "Item removido"
    assert session.exec(select(Photo).execution_options(**INCLUDE_DELETED)).all() == []
    assert admin_client.post(f"/api/admin/bazaar/{item['id']}/restore").status_code == 409
    assert admin_client.get("/api/admin/trash").json() == []
    assert new_item(admin_client)["slug"] == "coleira-de-couro-2"


def test_bazar_whatsapp_setting(admin_client, client):
    body = client.get("/api/settings/public").json()
    r = admin_client.put("/api/admin/settings", json={**body, "bazar_whatsapp": "(77) 99999-0000"})
    assert r.json()["bazar_whatsapp"] == "5577999990000"
    r = admin_client.put("/api/admin/settings", json={**body, "bazar_whatsapp": "  "})
    assert r.json()["bazar_whatsapp"] is None
    assert admin_client.put("/api/admin/settings", json={**body, "bazar_whatsapp": "123"}).status_code == 422


def test_item_whatsapp_overrides_the_default(admin_client, client):
    item = new_item(admin_client, whatsapp="(77) 98888-1111")
    assert item["whatsapp"] == "5577988881111"
    assert client.get(f"/api/bazaar/{item['slug']}").json()["whatsapp"] == "5577988881111"
    url = f"/api/admin/bazaar/{item['id']}"
    assert admin_client.patch(url, json={"whatsapp": "123"}).status_code == 422
    # A rename leaves it alone; empty or null goes back to the bazar's default.
    assert admin_client.patch(url, json={"name": "Outra"}).json()["whatsapp"] == "5577988881111"
    assert admin_client.patch(url, json={"whatsapp": " "}).json()["whatsapp"] is None
    assert new_item(admin_client, whatsapp="")["whatsapp"] is None
