import uuid
from datetime import timedelta

from sqlmodel import select

from app import cloudflare
from app.cli import main as cli
from app.config import config
from app.db import INCLUDE_DELETED
from app.models.animal import Animal
from app.models.pending_purge import PendingPurge
from app.models.photo import Photo
from app.models.private_file import PrivateFile
from app.timeutil import utcnow
from tests.helpers import adopt, image_bytes, new_animal, new_person, upload


def test_cloudflare_retries_a_withdrawal_after_the_origin_files_move(
    admin_client, session, media_dir, monkeypatch
):
    monkeypatch.setattr(config, "cloudflare_zone_id", "test-zone")
    monkeypatch.setattr(config, "cloudflare_api_token", "test-token")
    calls: list[list[str]] = []
    monkeypatch.setattr(cloudflare, "_send", calls.append)
    animal = new_animal(admin_client)
    photo = upload(admin_client, animal["id"], data=image_bytes(size=(100, 100)))
    filename = photo["url"].split("/")[-1]
    prefix = photo["url"].removesuffix(".webp")
    assert calls == [[prefix]]

    def unavailable(prefixes):
        assert prefixes == [prefix]
        assert not (media_dir / "public" / filename).exists()
        raise OSError("offline")

    monkeypatch.setattr(cloudflare, "_send", unavailable)
    assert admin_client.delete(f"/api/admin/photos/{photo['id']}").status_code == 204
    assert session.exec(select(PendingPurge.prefix)).all() == [prefix]

    monkeypatch.setattr(cloudflare, "_send", calls.append)
    assert cli(["maintenance"]) == 0
    assert calls == [[prefix], [prefix]]
    assert not session.exec(select(PendingPurge)).all()


def test_maintenance_expires_trash_and_orphan_terms(admin_client, client, session, media_dir):
    animal = new_animal(admin_client, private_notes="nota antiga")
    active = new_animal(admin_client, name="Lili")
    photo = upload(admin_client, animal["id"], data=image_bytes(size=(100, 100)))
    animal_url = f"/api/admin/animals/{animal['id']}"
    photo_path = photo["url"].split("/")[-1].removesuffix(".webp")
    assert admin_client.delete(animal_url).status_code == 204
    assert admin_client.get("/api/admin/trash").json()[0]["id"] == animal["id"]

    terms = []
    for name in ("attached.pdf", "unused.pdf"):
        response = admin_client.post(
            "/api/admin/files", files={"file": (name, b"%PDF-1.4 fake", "application/pdf")}
        )
        assert response.status_code == 201, response.text
        terms.append(response.json())
    attached, orphan = terms
    adopter = new_person(admin_client, adopter=True)
    adoption = adopt(admin_client, active["id"], adopter["id"], term_file_id=attached["id"])
    assert adoption.status_code == 201, adoption.text
    assert (
        admin_client.request(
            "DELETE", f"/api/admin/adoptions/{adoption.json()['id']}", json={"status": "available"}
        ).status_code
        == 204
    )

    options = {"execution_options": INCLUDE_DELETED}
    old = utcnow() - timedelta(days=31)
    row = session.get_one(Animal, uuid.UUID(animal["id"]), **options)
    row.deleted_at = old
    session.get_one(Photo, uuid.UUID(photo["id"]), **options).deleted_at = old
    for term in terms:
        session.get_one(PrivateFile, uuid.UUID(term["id"])).created_at = old
    session.commit()

    assert cli(["maintenance"]) == 0
    session.refresh(row)
    assert row.purged_at is not None and row.private_notes == ""
    assert not list((media_dir / "private").glob(f"{photo_path}*"))
    assert admin_client.get(orphan["url"]).status_code == 404
    assert admin_client.get(attached["url"]).status_code == 200
    assert admin_client.post(f"{animal_url}/restore").status_code == 409
    assert client.get("/api/animals/billi").status_code == 404
    recreated = new_animal(admin_client)
    assert recreated["slug"] == "billi-2"


def test_reconcile_withdraws_a_photo_missing_from_the_restored_database(media_dir):
    filename = f"{uuid.uuid4().hex}.webp"
    public = media_dir / "public" / filename
    public.write_bytes(b"photo from after the database dump")

    assert cli(["reconcile-files"]) == 0
    assert not public.exists()
    assert (media_dir / "private" / filename).exists()
