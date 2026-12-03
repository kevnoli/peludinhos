from tests.helpers import adopt, foster, new_animal, new_person


def status_of(client, animal):
    return client.get(f"/api/animals/{animal['slug']}").json()["status"]


def public_texts(client, animal):
    return [e["text"] for e in client.get(f"/api/animals/{animal['slug']}/timeline").json()]


def test_adoption_flow(admin_client, client):
    animal = new_animal(admin_client, name="Lili", sex="female")
    lt = new_person(admin_client, name="LT Ana", whatsapp="77911112222")
    foster(admin_client, animal["id"], lt["id"], "2026-11-20")
    maria = new_person(admin_client, adopter=True)
    r = adopt(admin_client, animal["id"], maria["id"], term_signed=True, notes="ok")
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["status"] == "active" and a["person"]["full_name"] == "Maria Souza"
    assert status_of(client, animal) == "adopted"
    assert public_texts(client, animal)[0] == "Adotada!"
    assert "Maria" not in str(client.get(f"/api/animals/{animal['slug']}/timeline").json())
    admin = admin_client.get(f"/api/admin/animals/{animal['id']}").json()
    assert admin["active_adoption"]["person"]["id"] == maria["id"] and admin["current_stay"] is None
    stays = admin_client.get(f"/api/admin/people/{lt['id']}").json()["foster_stays"]
    assert stays[0]["ended_at"] == a["adopted_at"]  # stay closed at the adoption
    # Retrying the same request returns the same adoption.
    assert adopt(admin_client, animal["id"], maria["id"]).json()["id"] == a["id"]
    other = new_person(admin_client, name="Outra", whatsapp="77933334444")
    assert adopt(admin_client, animal["id"], other["id"]).status_code == 409


def test_adoption_needs_full_adopter_data_and_consent(admin_client):
    animal = new_animal(admin_client)
    p = new_person(admin_client)
    r = adopt(admin_client, animal["id"], p["id"])
    assert r.status_code == 422
    assert r.json()["detail"]["missing"] == ["cpf", "street", "number", "neighborhood", "city", "cep"]
    full = new_person(admin_client, name="Completa", whatsapp="77955556666", adopter=True)
    assert adopt(admin_client, animal["id"], full["id"], consent=False).status_code == 422


def test_return_sends_to_foster(admin_client, client):
    animal = new_animal(admin_client)
    maria = new_person(admin_client, adopter=True)
    a = adopt(admin_client, animal["id"], maria["id"], "2026-11-21").json()
    lt = new_person(admin_client, name="LT", whatsapp="77911112222")
    body = {"returned_at": "2026-11-20", "return_reason": "mudança", "foster_person_id": lt["id"]}
    assert admin_client.post(f"/api/admin/adoptions/{a['id']}/return", json=body).status_code == 422
    body["returned_at"] = "2026-11-28"
    r = admin_client.post(f"/api/admin/adoptions/{a['id']}/return", json=body)
    assert r.status_code == 200 and r.json()["status"] == "returned"
    assert status_of(client, animal) == "in_foster"
    assert public_texts(client, animal)[0] == "Voltou para um LT"
    assert "mudança" not in str(client.get(f"/api/animals/{animal['slug']}/timeline").json())
    # Retry: same result, nothing new.
    again = admin_client.post(f"/api/admin/adoptions/{a['id']}/return", json=body)
    assert again.json() == r.json()
    assert len(admin_client.get(f"/api/admin/people/{lt['id']}").json()["foster_stays"]) == 1


def test_change_of_foster_closes_previous(admin_client, client):
    animal = new_animal(admin_client)
    a = new_person(admin_client, name="A", whatsapp="77911110001")
    b = new_person(admin_client, name="B", whatsapp="77911110002")
    first = foster(admin_client, animal["id"], a["id"], "2026-11-20").json()
    assert foster(admin_client, animal["id"], a["id"], "2026-11-20").json()["id"] == first["id"]
    assert foster(admin_client, animal["id"], b["id"], "2026-11-19").status_code == 422
    second = foster(admin_client, animal["id"], b["id"], "2026-11-26").json()
    assert (
        admin_client.get(f"/api/admin/foster-stays/{first['id']}").json()["ended_at"] == second["started_at"]
    )
    assert (
        admin_client.get(f"/api/admin/animals/{animal['id']}").json()["current_stay"]["person"]["id"]
        == b["id"]
    )
    assert public_texts(client, animal)[:2] == ["Mudou de LT", "Foi para um LT"]


def test_foster_refused_with_active_adoption(admin_client):
    animal = new_animal(admin_client)
    adopt(admin_client, animal["id"], new_person(admin_client, adopter=True)["id"])
    lt = new_person(admin_client, name="LT", whatsapp="77911112222")
    assert foster(admin_client, animal["id"], lt["id"]).status_code == 409


def test_end_stay_asks_next_status(admin_client, client):
    animal = new_animal(admin_client)
    stay = foster(admin_client, animal["id"], new_person(admin_client)["id"], "2026-11-20").json()
    url = f"/api/admin/foster-stays/{stay['id']}/end"
    assert (
        admin_client.post(url, json={"ended_at": "2026-11-29", "next_status": "in_foster"}).status_code == 422
    )
    assert (
        admin_client.post(url, json={"ended_at": "2026-11-19", "next_status": "available"}).status_code == 422
    )
    r = admin_client.post(url, json={"ended_at": "2026-11-29", "next_status": "available"})
    assert r.status_code == 200 and r.json()["ended_at"]
    assert status_of(client, animal) == "available"
    assert (
        admin_client.post(url, json={"ended_at": "2026-11-30", "next_status": "rescued"}).json() == r.json()
    )


def test_status_can_leave_in_foster_while_stay_stays_open(admin_client, client):
    animal = new_animal(admin_client)
    foster(admin_client, animal["id"], new_person(admin_client)["id"])
    r = admin_client.post(
        "/api/admin/timeline",
        json={
            "animal_id": animal["id"],
            "occurred_at": "2026-11-27",
            "type": "update",
            "new_status": "available",
        },
    )
    assert r.status_code == 201
    assert admin_client.get(f"/api/admin/animals/{animal['id']}").json()["current_stay"] is not None


def test_death_closes_stay_and_keeps_adoption(admin_client):
    animal = new_animal(admin_client)
    stay = foster(admin_client, animal["id"], new_person(admin_client)["id"], "2026-11-20").json()
    admin_client.post(
        "/api/admin/timeline",
        json={
            "animal_id": animal["id"],
            "occurred_at": "2026-11-28",
            "type": "death",
            "new_status": "deceased",
        },
    )
    assert admin_client.get(f"/api/admin/foster-stays/{stay['id']}").json()["ended_at"]
    adopted = new_animal(admin_client, name="Nina", sex="female")
    a = adopt(
        admin_client,
        adopted["id"],
        new_person(admin_client, name="M", whatsapp="77900000001", adopter=True, cpf="11144477735")["id"],
    ).json()
    r = admin_client.post(
        "/api/admin/timeline",
        json={
            "animal_id": adopted["id"],
            "occurred_at": "2026-12-01",
            "type": "death",
            "new_status": "deceased",
        },
    )
    assert r.status_code == 201
    assert admin_client.get(f"/api/admin/adoptions/{a['id']}").json()["status"] == "active"


def test_delete_adoption_requires_new_status(admin_client, client):
    animal = new_animal(admin_client, name="Luna", sex="female")
    a = adopt(admin_client, animal["id"], new_person(admin_client, adopter=True)["id"]).json()
    r = admin_client.delete(f"/api/admin/adoptions/{a['id']}")
    assert r.status_code == 409 and "Informe o novo status" in r.json()["detail"]
    assert (
        admin_client.request(
            "DELETE", f"/api/admin/adoptions/{a['id']}", json={"status": "adopted"}
        ).status_code
        == 409
    )
    r = admin_client.request("DELETE", f"/api/admin/adoptions/{a['id']}", json={"status": "available"})
    assert r.status_code == 204
    assert status_of(client, animal) == "available"
    # Restoring needs Adotado back (an active adoption needs Adotado or Óbito).
    assert admin_client.post(f"/api/admin/adoptions/{a['id']}/restore").status_code == 409
    r = admin_client.post(f"/api/admin/adoptions/{a['id']}/restore", json={"status": "adopted"})
    assert r.status_code == 200
    assert status_of(client, animal) == "adopted"


def test_restore_refused_when_another_is_active(admin_client):
    animal = new_animal(admin_client, name="Luna", sex="female")
    first = adopt(admin_client, animal["id"], new_person(admin_client, adopter=True)["id"]).json()
    admin_client.request("DELETE", f"/api/admin/adoptions/{first['id']}", json={"status": "available"})
    other = new_person(admin_client, name="Outra", whatsapp="77900000002", adopter=True, cpf="11144477735")
    adopt(admin_client, animal["id"], other["id"], "2026-12-01")
    r = admin_client.post(f"/api/admin/adoptions/{first['id']}/restore", json={"status": "adopted"})
    assert r.status_code == 409 and "adoção ativa" in r.json()["detail"]


def test_delete_stay_of_in_foster_animal(admin_client, client):
    animal = new_animal(admin_client)
    stay = foster(admin_client, animal["id"], new_person(admin_client)["id"]).json()
    assert admin_client.delete(f"/api/admin/foster-stays/{stay['id']}").status_code == 409
    r = admin_client.request("DELETE", f"/api/admin/foster-stays/{stay['id']}", json={"status": "rescued"})
    assert r.status_code == 204 and status_of(client, animal) == "rescued"


def test_relations_follow_the_animal(admin_client):
    animal = new_animal(admin_client)
    stay = foster(admin_client, animal["id"], new_person(admin_client)["id"]).json()
    admin_client.delete(f"/api/admin/animals/{animal['id']}")
    assert admin_client.get(f"/api/admin/foster-stays/{stay['id']}").status_code == 404
    assert (
        admin_client.post(
            f"/api/admin/foster-stays/{stay['id']}/restore", json={"status": "in_foster"}
        ).status_code
        == 409
    )
    admin_client.post(f"/api/admin/animals/{animal['id']}/restore")
    assert admin_client.get(f"/api/admin/animals/{animal['id']}").json()["current_stay"]["id"] == stay["id"]


def test_anonymized_person_cant_be_picked(admin_client):
    animal = new_animal(admin_client)
    lt = new_person(admin_client)
    stay = foster(admin_client, animal["id"], lt["id"]).json()
    admin_client.post(
        f"/api/admin/foster-stays/{stay['id']}/end",
        json={"ended_at": "2026-11-29", "next_status": "available"},
    )
    admin_client.post(f"/api/admin/people/{lt['id']}/anonymize")
    assert foster(admin_client, animal["id"], lt["id"], "2026-11-30").status_code == 422


def test_deleting_adoption_takes_its_public_entry(admin_client, client):
    animal = new_animal(admin_client, name="Luna", sex="female")
    a = adopt(admin_client, animal["id"], new_person(admin_client, adopter=True)["id"]).json()
    assert "Adotada!" in public_texts(client, animal)
    r = admin_client.request("DELETE", f"/api/admin/adoptions/{a['id']}", json={"status": "available"})
    assert r.status_code == 204
    assert "Adotada!" not in public_texts(client, animal)
    r = admin_client.post(f"/api/admin/adoptions/{a['id']}/restore", json={"status": "adopted"})
    assert r.status_code == 200
    assert public_texts(client, animal).count("Adotada!") == 1


def test_deleting_one_adoption_keeps_another_on_the_same_day(admin_client, client):
    animal = new_animal(admin_client, name="Luna", sex="female")
    maria = new_person(admin_client, adopter=True)
    lt = new_person(admin_client, name="LT Ana", whatsapp="77911112222")
    first = adopt(admin_client, animal["id"], maria["id"]).json()
    body = {"returned_at": "2026-11-30", "foster_person_id": lt["id"]}
    assert admin_client.post(f"/api/admin/adoptions/{first['id']}/return", json=body).status_code == 200
    second = adopt(admin_client, animal["id"], maria["id"]).json()
    assert public_texts(client, animal).count("Adotada!") == 2
    r = admin_client.request("DELETE", f"/api/admin/adoptions/{second['id']}", json={"status": "available"})
    assert r.status_code == 204
    assert public_texts(client, animal).count("Adotada!") == 1


def test_deleting_stay_takes_its_public_entry_and_hides_it_from_trash(admin_client, client):
    animal = new_animal(admin_client)
    stay = foster(admin_client, animal["id"], new_person(admin_client)["id"]).json()
    assert "Foi para um LT" in public_texts(client, animal)
    r = admin_client.request("DELETE", f"/api/admin/foster-stays/{stay['id']}", json={"status": "available"})
    assert r.status_code == 204
    assert "Foi para um LT" not in public_texts(client, animal)
    assert not [i for i in admin_client.get("/api/admin/trash").json() if i["entity"] == "timeline"]
    r = admin_client.post(f"/api/admin/foster-stays/{stay['id']}/restore", json={"status": "in_foster"})
    assert r.status_code == 200
    assert public_texts(client, animal).count("Foi para um LT") == 1


def test_person_with_only_deleted_history_reports_it(admin_client):
    animal = new_animal(admin_client)
    person = new_person(admin_client)
    stay = foster(admin_client, animal["id"], person["id"]).json()
    admin_client.request("DELETE", f"/api/admin/foster-stays/{stay['id']}", json={"status": "available"})
    detail = admin_client.get(f"/api/admin/people/{person['id']}").json()
    assert detail["foster_stays"] == [] and detail["has_history"] is True


def test_deleting_a_changed_stay_takes_its_own_entry(admin_client, client):
    animal = new_animal(admin_client)
    foster(admin_client, animal["id"], new_person(admin_client)["id"], "2026-11-25")
    second = foster(
        admin_client,
        animal["id"],
        new_person(admin_client, name="B", whatsapp="77911112222")["id"],
        "2026-11-25",
    ).json()
    assert public_texts(client, animal).count("Mudou de LT") == 1
    r = admin_client.request(
        "DELETE", f"/api/admin/foster-stays/{second['id']}", json={"status": "available"}
    )
    assert r.status_code == 204
    texts = public_texts(client, animal)
    assert "Mudou de LT" not in texts and "Foi para um LT" in texts


def test_deleting_the_older_same_day_adoption_keeps_the_newer_entry(admin_client, client):
    animal = new_animal(admin_client, name="Luna", sex="female")
    maria = new_person(admin_client, adopter=True)
    lt = new_person(admin_client, name="LT Ana", whatsapp="77911112222")
    first = adopt(admin_client, animal["id"], maria["id"]).json()
    body = {"returned_at": "2026-11-30", "foster_person_id": lt["id"]}
    admin_client.post(f"/api/admin/adoptions/{first['id']}/return", json=body)
    adopt(admin_client, animal["id"], maria["id"])
    admin_client.request("DELETE", f"/api/admin/adoptions/{first['id']}")
    entries = client.get(f"/api/animals/{animal['slug']}/timeline").json()
    assert [e["text"] for e in entries].count("Adotada!") == 1


def test_deleting_an_ended_stay_takes_its_exit_entry(admin_client, client):
    animal = new_animal(admin_client)
    stay = foster(admin_client, animal["id"], new_person(admin_client)["id"]).json()
    end = {"ended_at": "2026-11-28", "next_status": "available"}
    assert admin_client.post(f"/api/admin/foster-stays/{stay['id']}/end", json=end).status_code == 200
    assert admin_client.request("DELETE", f"/api/admin/foster-stays/{stay['id']}").status_code == 204
    texts = public_texts(client, animal)
    assert "Saiu do LT" not in texts and "Foi para um LT" not in texts
    assert admin_client.post(f"/api/admin/foster-stays/{stay['id']}/restore").status_code == 200
    texts = public_texts(client, animal)
    assert texts.count("Saiu do LT") == 1 and texts.count("Foi para um LT") == 1


def test_deleting_one_of_two_same_day_ended_stays_takes_its_own_exit(admin_client, client):
    animal = new_animal(admin_client)
    people = [
        new_person(admin_client, name=n, whatsapp=w)["id"]
        for n, w in (("A", "77911110001"), ("B", "77911110002"))
    ]
    stays = []
    for person, nxt in zip(people, ("in_treatment", "available"), strict=True):
        stay = foster(admin_client, animal["id"], person, "2026-11-25").json()
        end = {"ended_at": "2026-11-25", "next_status": nxt}
        assert admin_client.post(f"/api/admin/foster-stays/{stay['id']}/end", json=end).status_code == 200
        stays.append(stay)
    assert admin_client.request("DELETE", f"/api/admin/foster-stays/{stays[0]['id']}").status_code == 204
    entries = client.get(f"/api/animals/{animal['slug']}/timeline").json()
    exits = [e for e in entries if e["text"] == "Saiu do LT"]
    assert len(exits) == 1 and exits[0]["new_status"] == "available"


def test_stay_entries_follow_the_stay_through_restore_and_edits(admin_client, client):
    animal = new_animal(admin_client)
    stay = foster(admin_client, animal["id"], new_person(admin_client)["id"]).json()
    end = {"ended_at": "2026-11-28", "next_status": "available"}
    assert admin_client.post(f"/api/admin/foster-stays/{stay['id']}/end", json=end).status_code == 200
    opening = next(
        e
        for e in client.get(f"/api/animals/{animal['slug']}/timeline").json()
        if e["text"] == "Foi para um LT"
    )
    r = admin_client.patch(f"/api/admin/timeline/{opening['id']}", json={"text": "Foi para o LT da Ana"})
    assert r.status_code == 200
    url = f"/api/admin/foster-stays/{stay['id']}"
    for _ in range(2):  # delete, restore, delete again
        assert admin_client.request("DELETE", url).status_code == 204
        assert public_texts(client, animal) == []
        if _ == 0:
            assert admin_client.post(f"{url}/restore").status_code == 200
            assert sorted(public_texts(client, animal)) == ["Foi para o LT da Ana", "Saiu do LT"]
