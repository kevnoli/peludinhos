import pytest
from PIL import Image

from tests.helpers import image_bytes, new_animal, upload


def files(media_dir, folder, path):
    return sorted(p.name for p in (media_dir / folder).glob(f"{path}*"))


def path_of(photo) -> str:
    assert photo["url"].startswith("/photos/"), "only public photos have a path in their URL"
    return photo["url"].removeprefix("/photos/").removesuffix(".webp")


@pytest.fixture
def animal(admin_client):
    return new_animal(admin_client)


def test_gallery_upload_resizes_strips_exif_and_publishes(admin_client, client, animal, media_dir):
    p = upload(admin_client, animal["id"], data=image_bytes(size=(4000, 3000), exif=True))
    path = path_of(p)
    assert files(media_dir, "public", path) == [f"{path}.jpg", f"{path}.webp", f"{path}_480.webp"]
    assert files(media_dir, "private", path) == []
    big = Image.open(media_dir / "public" / f"{path}.webp")
    assert big.size == (1200, 1600)  # EXIF orientation applied before stripping
    assert not big.getexif()
    assert max(Image.open(media_dir / "public" / f"{path}.jpg").size) == 1200
    pub = client.get("/api/animals/billi").json()
    assert pub["cover"]["id"] == p["id"] and p["is_cover"]


def test_rejects_non_images(admin_client, animal):
    r = admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "animal", "animal_id": animal["id"]},
        files={"file": ("x.jpg", b"%PDF-1.4 not an image", "image/jpeg")},
    )
    assert r.status_code == 422


def test_accepts_png_with_alpha(admin_client, animal):
    import io

    buf = io.BytesIO()
    Image.new("RGBA", (300, 200), (0, 0, 0, 0)).save(buf, "PNG")
    upload(admin_client, animal["id"], data=buf.getvalue())


def test_deleted_photo_files_go_private_and_cover_moves(admin_client, client, animal, media_dir):
    first = upload(admin_client, animal["id"])
    second = upload(admin_client, animal["id"])
    path = path_of(first)
    assert admin_client.delete(f"/api/admin/photos/{first['id']}").status_code == 204
    assert files(media_dir, "public", path) == []
    assert len(files(media_dir, "private", path)) == 3
    pub = client.get("/api/animals/billi").json()
    assert [x["id"] for x in pub["photos"]] == [second["id"]]
    assert pub["cover"]["id"] == second["id"]
    # Admin can still see it through the private file route.
    assert admin_client.get(f"/api/admin/files/{first['id']}?v=480").status_code == 200
    assert client.get(f"/api/admin/files/{first['id']}").status_code == 401
    restored = admin_client.post(f"/api/admin/photos/{first['id']}/restore").json()
    assert restored["is_cover"] is False
    assert len(files(media_dir, "public", path)) == 3


def test_set_cover(admin_client, client, animal):
    upload(admin_client, animal["id"])
    second = upload(admin_client, animal["id"])
    admin_client.patch(f"/api/admin/photos/{second['id']}", json={"is_cover": True})
    covers = [p for p in client.get("/api/animals/billi").json()["photos"] if p["is_cover"]]
    assert [c["id"] for c in covers] == [second["id"]]


def test_timeline_photo_follows_entry_visibility(admin_client, client, animal, media_dir):
    p = upload(admin_client, animal["id"], owner_kind="timeline")
    assert p["url"].startswith("/api/admin/files/")  # private until attached
    e = admin_client.post(
        "/api/admin/timeline",
        json={
            "animal_id": animal["id"],
            "occurred_at": "2026-11-25",
            "type": "update",
            "text": "Foto nova",
            "photo_id": p["id"],
        },
    ).json()
    path = path_of(e["photo"])
    assert len(files(media_dir, "public", path)) == 3
    # Timeline photos don't join the gallery.
    assert client.get("/api/animals/billi").json()["photos"] == []
    admin_client.patch(f"/api/admin/timeline/{e['id']}", json={"is_public": False})
    assert files(media_dir, "public", path) == []
    admin_client.patch(f"/api/admin/timeline/{e['id']}", json={"is_public": True})
    assert len(files(media_dir, "public", path)) == 3
    admin_client.delete(f"/api/admin/timeline/{e['id']}")
    assert files(media_dir, "public", path) == []
    admin_client.post(f"/api/admin/timeline/{e['id']}/restore")
    assert len(files(media_dir, "public", path)) == 3


def test_deleting_animal_withdraws_its_photos(admin_client, animal, media_dir):
    path = path_of(upload(admin_client, animal["id"]))
    admin_client.delete(f"/api/admin/animals/{animal['id']}")
    assert files(media_dir, "public", path) == []
    admin_client.post(f"/api/admin/animals/{animal['id']}/restore")
    assert len(files(media_dir, "public", path)) == 3


def test_photo_of_another_animal_cant_be_attached(admin_client, animal):
    other = new_animal(admin_client, name="Dalila", sex="female")
    p = upload(admin_client, other["id"], owner_kind="timeline")
    r = admin_client.post(
        "/api/admin/timeline",
        json={"animal_id": animal["id"], "occurred_at": "2026-11-25", "type": "update", "photo_id": p["id"]},
    )
    assert r.status_code == 422


def test_too_large(admin_client, animal, monkeypatch):
    from app.config import config

    monkeypatch.setattr(config, "max_upload_bytes", 1000)
    r = admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "animal", "animal_id": animal["id"]},
        files={"file": ("x.jpg", image_bytes(), "image/jpeg")},
    )
    assert r.status_code == 413


def test_reconcile_moves_misplaced_files(admin_client, animal, media_dir):
    import shutil

    from app.cli import main as cli

    path = path_of(upload(admin_client, animal["id"]))
    for name in files(media_dir, "public", path):
        shutil.move(media_dir / "public" / name, media_dir / "private" / name)
    assert cli(["reconcile-files"]) == 0
    assert len(files(media_dir, "public", path)) == 3


@pytest.mark.parametrize("flow", ["adoptions", "foster-stays"])
def test_flow_photo_follows_parent(admin_client, animal, media_dir, flow):
    from tests.helpers import adopt, foster, new_person

    person = new_person(admin_client, adopter=True)
    register, status = (adopt, "adopted") if flow == "adoptions" else (foster, "in_foster")
    record = register(admin_client, animal["id"], person["id"]).json()
    entry = admin_client.get(f"/api/admin/animals/{animal['id']}/timeline").json()[0]
    timeline = f"/api/admin/timeline/{entry['id']}"
    photo = upload(admin_client, animal["id"], "timeline")
    path = path_of(admin_client.patch(timeline, json={"photo_id": photo["id"]}).json()["photo"])
    parent = f"/api/admin/{flow}/{record['id']}"
    assert admin_client.request("DELETE", parent, json={"status": "available"}).status_code == 204
    assert not files(media_dir, "public", path)
    assert admin_client.post(timeline + "/restore").status_code == 409
    assert admin_client.post(parent + "/restore", json={"status": status}).status_code == 200
    assert len(files(media_dir, "public", path)) == 3


def test_detached_photo_stays_private(admin_client, animal, media_dir):
    import uuid

    photo = upload(admin_client, animal["id"], "timeline")
    body = {"animal_id": animal["id"], "photo_id": photo["id"], "type": "update", "occurred_at": "2026-11-25"}
    entry = admin_client.post("/api/admin/timeline", json=body).json()
    path = path_of(entry["photo"])
    url = f"/api/admin/timeline/{entry['id']}"
    assert admin_client.patch(url, json={"photo_id": str(uuid.uuid4())}).status_code == 404
    assert admin_client.patch(url, json={"photo_id": None}).status_code == 200
    assert admin_client.post(f"/api/admin/photos/{photo['id']}/restore").status_code == 200
    assert not files(media_dir, "public", path)
