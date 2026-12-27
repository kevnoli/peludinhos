import io

from sqlmodel import select

from app.cli import main as cli
from app.config import config
from app.erasure import replay
from app.models.adoption import Adoption
from app.models.person import Person
from app.models.private_file import PrivateFile
from tests.helpers import adopt, new_animal, new_person


def upload_term(client) -> dict:
    r = client.post(
        "/api/admin/files",
        data={"kind": "adoption_term"},
        files={"file": ("termo.pdf", io.BytesIO(b"%PDF-1.4 termo"), "application/pdf")},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_term_upload_is_private_and_logged(admin_client, client):
    term = upload_term(admin_client)
    r = admin_client.get(term["url"])
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["cache-control"] == "no-store"
    assert client.get(term["url"]).status_code == 401
    events = admin_client.get("/api/admin/audit").json()["items"]
    assert any(e["entity_id"] == term["id"] and e["action"] == "open_file" for e in events)
    bad = admin_client.post(
        "/api/admin/files", files={"file": ("x.pdf", io.BytesIO(b"nope"), "application/pdf")}
    )
    assert bad.status_code == 422


def test_anonymize_clears_person_and_adoption_details(admin_client, session, media_dir):
    animal = new_animal(admin_client)
    maria = new_person(admin_client, adopter=True, notes="gosta de gatos")
    term = upload_term(admin_client)
    a = adopt(
        admin_client,
        animal["id"],
        maria["id"],
        term_signed=True,
        term_file_id=term["id"],
        notes="visitar em janeiro",
    ).json()
    r = admin_client.post(f"/api/admin/people/{maria['id']}/anonymize")
    assert r.status_code == 200
    p = r.json()
    assert p["full_name"] == "Pessoa removida" and p["whatsapp"] == "" and p["cpf_masked"] is None
    assert p["street"] == "" and p["notes"] == "" and p["anonymized_at"]
    row = session.get(Person, maria["id"])
    assert row.cpf_hash is None and row.cpf_encrypted is None
    adoption = session.get(Adoption, a["id"])
    assert adoption.notes == "" and adoption.term_file_id is None and adoption.term_signed
    assert session.exec(select(PrivateFile)).all() == []
    assert not list((media_dir / "private").glob("*.pdf"))
    assert maria["id"] in config.erasure_list.read_text()
    # The adoption stays in the animal's history, under "Pessoa removida".
    assert admin_client.get(f"/api/admin/adoptions/{a['id']}").json()["person"]["anonymized"] is True
    # The same CPF can be registered again.
    new_person(admin_client, name="Maria de novo", adopter=True)


def test_failed_offsite_copy_erases_nothing(admin_client, session, monkeypatch):
    animal = new_animal(admin_client)
    maria = new_person(admin_client, adopter=True)
    adopt(admin_client, animal["id"], maria["id"])
    monkeypatch.setattr(config, "erasure_upload_cmd", "false")
    r = admin_client.post(f"/api/admin/people/{maria['id']}/anonymize")
    assert r.status_code == 503
    session.expire_all()
    assert session.get(Person, maria["id"]).full_name == "Maria Souza"


def test_replay_erasures_after_restore(admin_client, session):
    animal = new_animal(admin_client)
    maria = new_person(admin_client, adopter=True)
    adopt(admin_client, animal["id"], maria["id"])
    admin_client.post(f"/api/admin/people/{maria['id']}/anonymize")
    # Simulate a backup from before the erasure coming back.
    row = session.get(Person, maria["id"])
    row.full_name, row.whatsapp, row.anonymized_at = "Maria Souza", "5577999990001", None
    session.add(row)
    session.commit()
    assert cli(["replay-erasures"]) == 0
    session.expire_all()
    assert session.get(Person, maria["id"]).full_name == "Pessoa removida"


def test_replay_counts_partial_repairs_once_per_person(admin_client, session):
    person = new_person(admin_client, adopter=True)
    animal = new_animal(admin_client)
    adoption = adopt(admin_client, animal["id"], person["id"]).json()
    assert admin_client.post(f"/api/admin/people/{person['id']}/anonymize").status_code == 200
    row = session.get(Person, person["id"])
    entry = session.get(Adoption, adoption["id"])
    ids = [row.id]
    assert replay(session, ids) == 0
    entry.notes = "restaurado"
    session.commit()
    assert replay(session, ids) == 1
    assert entry.notes == ""
    row.city = "Cidade"
    session.commit()
    assert replay(session, ids) == 1
    assert row.city == ""
    assert replay(session, ids) == 0


def test_cli_restore_with_status(admin_client, client):
    animal = new_animal(admin_client, name="Luna", sex="female")
    a = adopt(admin_client, animal["id"], new_person(admin_client, adopter=True)["id"]).json()
    admin_client.request("DELETE", f"/api/admin/adoptions/{a['id']}", json={"status": "available"})
    assert cli(["restore", "adoptions", a["id"]]) == 1  # needs --status
    assert cli(["restore", "adoptions", a["id"], "--status", "adopted"]) == 0
    assert client.get("/api/animals/luna").json()["status"] == "adopted"


def test_term_cannot_be_reused_and_old_shared_files_survive(admin_client, session):
    from tests.helpers import make_cpf

    first = new_person(admin_client, adopter=True)
    second = new_person(admin_client, adopter=True, cpf=make_cpf("123456789"))
    term = upload_term(admin_client)
    adopt(
        admin_client, new_animal(admin_client)["id"], first["id"], term_file_id=term["id"]
    ).raise_for_status()
    animal = new_animal(admin_client)
    assert adopt(admin_client, animal["id"], second["id"], term_file_id=term["id"]).status_code == 409
    other = adopt(admin_client, animal["id"], second["id"]).json()
    url = f"/api/admin/adoptions/{other['id']}"
    assert admin_client.patch(url, json={"term_file_id": term["id"]}).status_code == 409
    row = session.get(Adoption, other["id"])
    row.term_file_id = term["id"]
    session.commit()
    assert admin_client.post(f"/api/admin/people/{first['id']}/anonymize").status_code == 200
    assert admin_client.get(url).json()["term_file_id"] == term["id"]
    assert admin_client.get(term["url"]).status_code == 200
