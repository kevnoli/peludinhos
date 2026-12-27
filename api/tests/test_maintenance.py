import errno
import os
import uuid
from contextlib import contextmanager
from datetime import timedelta

import pytest
from sqlmodel import col, select, update

from app import cloudflare, photos
from app.cli import main as cli
from app.config import config
from app.db import INCLUDE_DELETED, engine
from app.media_lock import media_lock
from app.models.animal import Animal
from app.models.pending_purge import PendingPurge
from app.models.photo import Photo
from app.models.private_file import PrivateFile
from app.photos import reconcile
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


def _receipt(session, **state) -> str:
    path = uuid.uuid4().hex
    session.add(Photo(owner_kind="receipt", path=path, width=0, height=0, **state))
    session.commit()  # moves files too, so callers write the misplaced ones after this
    return path


def _names(media_dir, folder) -> set[str]:
    return {file.name for file in (media_dir / folder).iterdir()}


def test_reconcile_puts_every_kind_of_file_in_its_folder(session, media_dir, monkeypatch):
    queued: list[str] = []
    public, private = media_dir / "public", media_dir / "private"
    shown = _receipt(session, is_public=True)
    settled = _receipt(session, is_public=True)
    hidden = _receipt(session, is_public=False)
    deleted = _receipt(session, is_public=True, deleted_at=utcnow())
    pdf = _receipt(session, is_public=False, is_pdf=True)
    orphan = uuid.uuid4().hex
    monkeypatch.setattr(cloudflare, "queue", lambda _session, path: queued.append(path))

    (private / f"{shown}.jpg").write_bytes(b"the only variant")
    (public / f"{settled}.webp").write_bytes(b"already right")
    (public / f"{hidden}_480.webp").write_bytes(b"newer")
    (private / f"{hidden}_480.webp").write_bytes(b"older")
    (private / f"{hidden}.webp").write_bytes(b"already right")
    (public / f"{deleted}.webp").write_bytes(b"deleted")
    (public / f"{pdf}.pdf").write_bytes(b"receipt")
    (public / f"{orphan}.jpg").write_bytes(b"unknown")
    unrelated = {"robots.txt", f"{orphan}.png", f"{orphan}.webp.tmp"}
    for name in unrelated:
        (public / name).write_bytes(b"not a photo")

    assert reconcile(session) == 5
    assert _names(media_dir, "public") == {f"{shown}.jpg", f"{settled}.webp"} | unrelated
    assert _names(media_dir, "private") == {
        f"{hidden}_480.webp",
        f"{hidden}.webp",
        f"{deleted}.webp",
        f"{pdf}.pdf",
        f"{orphan}.jpg",
    }
    assert (private / f"{hidden}_480.webp").read_bytes() == b"newer"
    assert sorted(queued) == sorted([shown, hidden, deleted, pdf, orphan])
    assert reconcile(session) == 0


@pytest.mark.parametrize("missing", ["public", "private"])
def test_reconcile_works_without_one_of_the_folders(session, media_dir, missing):
    is_public = missing == "public"  # the photo belongs in the folder that doesn't exist
    path = _receipt(session, is_public=is_public)
    (media_dir / missing).rmdir()
    present = "private" if is_public else "public"
    (media_dir / present / f"{path}.webp").write_bytes(b"photo")

    assert reconcile(session) == 1
    assert _names(media_dir, missing) == {f"{path}.webp"}
    assert _names(media_dir, present) == set()


def test_reconcile_reads_rows_and_folders_only_after_taking_the_lock(session, media_dir, monkeypatch):
    path = _receipt(session, is_public=True)
    file = f"{path}.webp"
    (media_dir / "public" / file).write_bytes(b"photo")

    @contextmanager
    def lock_after_another_admin_hides_it(name="files"):
        # The other request held the lock first and finished its commit.
        with media_lock(name):
            with engine.begin() as other:
                other.execute(update(Photo).where(col(Photo.path) == path).values(is_public=False))
            (media_dir / "public" / file).rename(media_dir / "private" / file)
            yield

    monkeypatch.setattr(photos, "media_lock", lock_after_another_admin_hides_it)
    assert reconcile(session) == 0
    assert _names(media_dir, "public") == set()


@pytest.mark.parametrize("known", [True, False])
def test_reconcile_withdraws_a_file_copied_in_while_it_runs(session, media_dir, monkeypatch, known):
    """Copied by hand, without the lock, after the first look at the folders."""
    path = _receipt(session, is_public=False) if known else uuid.uuid4().hex
    list_folder = photos._listed
    listed = []

    def list_then_copy(folder):
        names = list_folder(folder)
        listed.append(folder)
        if len(listed) == 2:
            (media_dir / "public" / f"{path}.webp").write_bytes(b"photo")
        return names

    monkeypatch.setattr(photos, "_listed", list_then_copy)
    assert reconcile(session) == 1
    assert _names(media_dir, "public") == set()
    assert _names(media_dir, "private") == {f"{path}.webp"}


@pytest.mark.parametrize("is_public", [True, False])
def test_reconcile_ignores_a_broken_link_of_a_known_photo(session, media_dir, is_public):
    path = _receipt(session, is_public=is_public)
    wrong = media_dir / ("private" if is_public else "public")
    (wrong / f"{path}.webp").symlink_to("missing")
    assert reconcile(session) == 0


@pytest.mark.parametrize("folder", ["public", "private"])
@pytest.mark.parametrize("error", [errno.EACCES, errno.EIO, errno.ENOTDIR])
def test_maintenance_fails_when_a_folder_cannot_be_listed(media_dir, monkeypatch, folder, error):
    real = os.listdir

    def listdir(path):
        if path == media_dir / folder:
            raise OSError(error, os.strerror(error))
        return real(path)

    monkeypatch.setattr(os, "listdir", listdir)
    with pytest.raises(OSError, match=os.strerror(error)):
        cli(["maintenance"])
    with media_lock():  # and the lock is free again
        pass
