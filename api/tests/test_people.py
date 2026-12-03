from sqlmodel import select

from app.models.audit import AuditLog
from app.models.person import Person
from tests.helpers import ADDRESS, adopt, make_cpf, new_animal, new_person

CPF = make_cpf("529982247")


def test_cpf_is_encrypted_masked_and_validated(admin_client, session):
    p = new_person(admin_client, cpf=f"{CPF[:3]}.{CPF[3:6]}.{CPF[6:9]}-{CPF[9:]}")
    assert p["cpf_masked"] == f"•••.{CPF[3:6]}.{CPF[6:9]}-••"
    assert "cpf" not in p and "cpf_hash" not in p and "cpf_encrypted" not in p
    row = session.get(Person, p["id"])
    assert row.cpf_encrypted.startswith("v1:") and CPF not in row.cpf_encrypted
    assert row.cpf_hash and CPF not in row.cpf_hash
    assert (
        admin_client.post("/api/admin/people", json={"full_name": "X", "cpf": "123.456.789-00"}).status_code
        == 422
    )
    assert (
        admin_client.post("/api/admin/people", json={"full_name": "X", "cpf": "111.111.111-11"}).status_code
        == 422
    )


def test_whatsapp_gets_country_code(admin_client):
    assert new_person(admin_client, whatsapp="(77) 98888-1234")["whatsapp"] == "5577988881234"
    assert (
        admin_client.post("/api/admin/people", json={"full_name": "X", "whatsapp": "123"}).status_code == 422
    )


def test_duplicate_cpf_points_to_existing_person(admin_client):
    p = new_person(admin_client, cpf=CPF)
    r = admin_client.post("/api/admin/people", json={"full_name": "Outra", "cpf": CPF})
    assert r.status_code == 409
    assert r.json()["detail"]["person_id"] == p["id"]


def test_find_by_cpf_in_body(admin_client):
    p = new_person(admin_client, cpf=CPF)
    r = admin_client.post("/api/admin/people/find-by-cpf", json={"cpf": CPF})
    assert r.status_code == 200 and r.json()["id"] == p["id"]
    assert (
        admin_client.post("/api/admin/people/find-by-cpf", json={"cpf": make_cpf("111444777")}).status_code
        == 404
    )


def test_reveal_cpf_is_audited_without_the_value(admin_client, session):
    p = new_person(admin_client, cpf=CPF)
    r = admin_client.get(f"/api/admin/people/{p['id']}/cpf")
    assert r.json()["cpf"] == f"{CPF[:3]}.{CPF[3:6]}.{CPF[6:9]}-{CPF[9:]}"
    rows = session.exec(select(AuditLog).where(AuditLog.action == "reveal_cpf")).all()
    assert len(rows) == 1 and rows[0].entity_id == p["id"]
    assert CPF not in str([r.diff for r in session.exec(select(AuditLog)).all()])


def test_missing_for_adoption(admin_client):
    p = new_person(admin_client)
    assert p["missing_for_adoption"] == ["cpf", "street", "number", "neighborhood", "city", "cep"]
    r = admin_client.patch(f"/api/admin/people/{p['id']}", json={**ADDRESS, "cpf": CPF})
    assert r.json()["missing_for_adoption"] == []


def test_list_badges(admin_client, client):
    billi = new_animal(admin_client)
    lili = new_animal(admin_client, name="Lili", sex="female")
    maria = new_person(admin_client, adopter=True)
    new_person(admin_client, name="João Lima", whatsapp="77988887777")
    admin_client.post(
        f"/api/admin/animals/{billi['id']}/foster",
        json={"person_id": maria["id"], "started_at": "2026-11-20"},
    )
    admin_client.post(
        f"/api/admin/animals/{lili['id']}/adoptions",
        json={"person_id": maria["id"], "adopted_at": "2026-11-21", "consent": True},
    )
    people = {p["full_name"]: p for p in admin_client.get("/api/admin/people").json()}
    assert [(b["kind"], b["animal_name"]) for b in people["Maria Souza"]["badges"]] == [
        ("foster_current", "Billi"),
        ("adopted", "Lili"),
    ]
    assert people["João Lima"]["badges"] == []
    assert client.get("/api/admin/people").status_code == 401


def test_returned_adoption_badge_stays_until_adoption_is_deleted(admin_client):
    animal = new_animal(admin_client)
    adopter = new_person(admin_client, adopter=True)
    foster = new_person(admin_client, name="João Lima")
    adoption = adopt(admin_client, animal["id"], adopter["id"], "2026-11-21").json()
    adoption_url = f"/api/admin/adoptions/{adoption['id']}"
    response = admin_client.post(
        f"{adoption_url}/return",
        json={"returned_at": "2026-11-28", "return_reason": "Mudança", "foster_person_id": foster["id"]},
    )
    assert response.status_code == 200, response.text

    people = {p["id"]: p for p in admin_client.get("/api/admin/people").json()}
    badges = people[adopter["id"]]["badges"]
    assert badges == [
        {
            "kind": "adoption_returned",
            "animal_id": animal["id"],
            "animal_name": animal["name"],
            "animal_slug": animal["slug"],
        }
    ]
    assert admin_client.post("/api/admin/people/find-by-cpf", json={"cpf": CPF}).json()["badges"] == badges

    assert admin_client.delete(adoption_url).status_code == 204
    people = {p["id"]: p for p in admin_client.get("/api/admin/people").json()}
    assert people[adopter["id"]]["badges"] == []


def test_delete_only_without_history(admin_client, media_dir):
    lone = new_person(admin_client, name="Por engano")
    assert admin_client.delete(f"/api/admin/people/{lone['id']}").status_code == 204
    assert admin_client.get(f"/api/admin/people/{lone['id']}").status_code == 404
    assert lone["id"] in (media_dir / "secret" / "erasures.txt").read_text()
    animal = new_animal(admin_client)
    lt = new_person(admin_client, name="LT")
    admin_client.post(
        f"/api/admin/animals/{animal['id']}/foster", json={"person_id": lt["id"], "started_at": "2026-11-20"}
    )
    assert admin_client.delete(f"/api/admin/people/{lt['id']}").status_code == 409
