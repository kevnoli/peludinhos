from tests.helpers import new_animal


def test_public_gets_missing_not_raised(admin_client, client):
    a = new_animal(admin_client)
    f = admin_client.post(
        "/api/admin/fundraisers",
        json={"type": "vaquinha", "title": "Cirurgia do Billi", "goal_cents": 60000, "animal_id": a["id"]},
    ).json()
    r = admin_client.patch(f"/api/admin/fundraisers/{f['id']}", json={"raised_cents": 21000})
    assert r.json()["raised_cents"] == 21000 and r.json()["raised_updated_at"]
    pub = client.get("/api/fundraisers").json()[0]
    assert "raised_cents" not in pub
    assert pub["missing_cents"] == 39000
    assert pub["animal"]["slug"] == "billi"
    admin_client.patch(f"/api/admin/fundraisers/{f['id']}", json={"raised_cents": 70000})
    assert client.get("/api/fundraisers").json()[0]["missing_cents"] == 0


def test_no_goal_means_no_progress(admin_client, client):
    f = admin_client.post("/api/admin/fundraisers", json={"type": "transport", "title": "Carona"}).json()
    assert f["missing_cents"] is None
    r = admin_client.patch(f"/api/admin/fundraisers/{f['id']}", json={"raised_cents": 100})
    assert r.json()["raised_cents"] is None


def test_close_and_reopen_and_open_requests(admin_client, client):
    a = new_animal(admin_client)
    f = admin_client.post(
        "/api/admin/fundraisers", json={"type": "food", "title": "Ração", "animal_id": a["id"]}
    ).json()
    assert client.get("/api/animals").json()[0]["open_requests"] == [{"type": "food", "title": "Ração"}]
    closed = admin_client.post(f"/api/admin/fundraisers/{f['id']}/close").json()
    assert closed["status"] == "closed" and closed["closed_at"]
    assert client.get("/api/animals").json()[0]["open_requests"] == []
    assert [x["id"] for x in client.get("/api/fundraisers?status=closed").json()] == [f["id"]]
    assert admin_client.post(f"/api/admin/fundraisers/{f['id']}/reopen").json()["closed_at"] is None
    assert len(client.get("/api/fundraisers?animal=billi").json()) == 1


def test_settings(admin_client, client):
    assert client.get("/api/settings/public").json()["pix_city"] == "VITORIA DA CONQ"
    body = client.get("/api/settings/public").json() | {"pix_key": "pix@peludinhos.org", "pix_city": "X" * 16}
    assert admin_client.put("/api/admin/settings", json=body).status_code == 422
    body["pix_city"] = "VITORIA DA CONQ"
    assert admin_client.put("/api/admin/settings", json=body).status_code == 200
    assert client.get("/api/settings/public").json()["pix_key"] == "pix@peludinhos.org"
    assert client.put("/api/admin/settings", json=body).status_code == 401


def test_settings_group_link(admin_client, client):
    body = client.get("/api/settings/public").json()
    link = "https://chat.whatsapp.com/AbCdEfGhIjKlMnOpQrStUv"
    for bad in [
        f"{link}22:46{link}22:46",
        f"{link}22:46",
        "https://example.com/x",
        "chat.whatsapp.com/AbCdEfGhIj",
    ]:
        r = admin_client.put("/api/admin/settings", json=body | {"group_link": bad})
        assert r.status_code == 422, bad
        assert "chat.whatsapp.com" in r.text
    for good, saved in [
        (f" {link} ", link),
        (f"{link}?mode=ems_copy_t", f"{link}?mode=ems_copy_t"),
        ("", ""),
    ]:
        assert admin_client.put("/api/admin/settings", json=body | {"group_link": good}).status_code == 200
        assert client.get("/api/settings/public").json()["group_link"] == saved


def test_request_contact(admin_client, client):
    body = {
        "type": "transport",
        "title": "Carona",
        "contact_name": " Ana ",
        "contact_whatsapp": "(77) 99999-0000",
    }
    f = admin_client.post("/api/admin/fundraisers", json=body).json()
    assert (f["contact_name"], f["contact_whatsapp"]) == ("Ana", "5577999990000")
    pub = client.get("/api/fundraisers").json()[0]
    assert (pub["contact_name"], pub["contact_whatsapp"]) == ("Ana", "5577999990000")
    bad = admin_client.patch(f"/api/admin/fundraisers/{f['id']}", json={"contact_whatsapp": "123"})
    assert bad.status_code == 422
    r = admin_client.patch(
        f"/api/admin/fundraisers/{f['id']}", json={"contact_name": None, "contact_whatsapp": ""}
    )
    assert (r.json()["contact_name"], r.json()["contact_whatsapp"]) == ("", None)
    plain = admin_client.post("/api/admin/fundraisers", json={"type": "foster", "title": "LT"}).json()
    assert (plain["contact_name"], plain["contact_whatsapp"]) == ("", None)


def test_delete_goes_to_the_trash_unless_its_animal_took_it(admin_client, client):
    a = new_animal(admin_client)
    f = admin_client.post(
        "/api/admin/fundraisers", json={"type": "food", "title": "Ração", "animal_id": a["id"]}
    ).json()
    assert admin_client.delete(f"/api/admin/fundraisers/{f['id']}").status_code == 204
    assert client.get("/api/fundraisers").json() == []
    trash = admin_client.get("/api/admin/trash").json()
    assert [(t["entity"], t["id"], t["label"]) for t in trash] == [("fundraiser", f["id"], "Ração")]
    admin_client.post(f"/api/admin/fundraisers/{f['id']}/restore")
    assert [x["id"] for x in client.get("/api/fundraisers").json()] == [f["id"]]

    admin_client.delete(f"/api/admin/animals/{a['id']}")
    assert [t["entity"] for t in admin_client.get("/api/admin/trash").json()] == ["animal"]


RAFFLE = {"number_count": 300, "price_cents": 1000, "prizes": [{"name": "Pizza"}, {"name": "Bolo"}]}


def test_request_created_with_a_raffle(admin_client, client):
    f = admin_client.post(
        "/api/admin/fundraisers",
        json={"type": "vaquinha", "title": "Rifa", "raffle": RAFFLE | {"draw_on": "2026-12-20"}},
    ).json()
    assert f["raffle"]["number_count"] == 300 and f["raffle"]["sold_numbers"] == []
    assert f["raffle"]["draw_at"].startswith("2026-12-20T12:00:00")
    pub = client.get("/api/fundraisers").json()[0]["raffle"]
    assert pub["prizes"] == [
        {"name": "Pizza", "winning_number": None},
        {"name": "Bolo", "winning_number": None},
    ]
    # Not for requests that aren't money.
    r = admin_client.post(
        "/api/admin/fundraisers", json={"type": "transport", "title": "X", "raffle": RAFFLE}
    )
    assert r.status_code == 422
    r = admin_client.patch(f"/api/admin/fundraisers/{f['id']}", json={"type": "foster"})
    assert r.status_code == 422


def test_raffle_sold_numbers_and_winners(admin_client, client):
    f = admin_client.post("/api/admin/fundraisers", json={"type": "vaquinha", "title": "Vaquinha"}).json()
    assert f["raffle"] is None
    url = f"/api/admin/fundraisers/{f['id']}"
    assert admin_client.put(f"{url}/raffle/sales", json={"numbers": [1]}).status_code == 404

    # Added to an existing request.
    assert admin_client.patch(url, json={"raffle": RAFFLE}).status_code == 200
    r = admin_client.put(f"{url}/raffle/sales", json={"numbers": [24, 6, 6, 300]})
    assert r.json()["raffle"]["sold_numbers"] == [6, 24, 300]
    assert client.get("/api/fundraisers").json()[0]["raffle"]["sold_numbers"] == [6, 24, 300]
    assert admin_client.put(f"{url}/raffle/sales", json={"numbers": [301]}).status_code == 409
    assert admin_client.put(f"{url}/raffle/sales", json={"numbers": [0]}).status_code == 422

    # The draw waits for the sales to close.
    prizes = [{"name": "Pizza", "winning_number": 24}, {"name": "Bolo", "winning_number": 6}]
    assert admin_client.patch(url, json={"raffle": RAFFLE | {"prizes": prizes}}).status_code == 409
    assert admin_client.post(f"{url}/raffle/close").json()["raffle"]["sales_closed_at"]
    # Winners must be sold, distinct and inside the raffle.
    prizes[1]["winning_number"] = 7
    assert admin_client.patch(url, json={"raffle": RAFFLE | {"prizes": prizes}}).status_code == 409
    prizes[1]["winning_number"] = 24
    assert admin_client.patch(url, json={"raffle": RAFFLE | {"prizes": prizes}}).status_code == 422
    prizes[1]["winning_number"] = 6
    r = admin_client.patch(url, json={"raffle": RAFFLE | {"prizes": prizes}})
    # Editing the raffle keeps the sold numbers.
    assert r.json()["raffle"]["sold_numbers"] == [6, 24, 300]
    assert [p["winning_number"] for p in r.json()["raffle"]["prizes"]] == [24, 6]
    # A winner can't be unsold, and sold numbers can't fall outside the raffle.
    assert admin_client.put(f"{url}/raffle/sales", json={"numbers": [6, 300]}).status_code == 409
    assert admin_client.patch(url, json={"raffle": RAFFLE | {"number_count": 100}}).status_code == 409
    # Other edits leave the raffle alone; null removes it.
    assert admin_client.patch(url, json={"title": "Rifa de Natal"}).json()["raffle"]["sold_numbers"] == [
        6,
        24,
        300,
    ]
    assert admin_client.patch(url, json={"raffle": None}).json()["raffle"] is None


def test_raffle_sales_are_the_amount_raised(admin_client, client):
    f = admin_client.post(
        "/api/admin/fundraisers",
        json={"type": "vaquinha", "title": "Rifa", "goal_cents": 5000, "raffle": RAFFLE},
    ).json()
    assert f["raised_cents"] == 0
    url = f"/api/admin/fundraisers/{f['id']}"
    r = admin_client.put(f"{url}/raffle/sales", json={"numbers": [1, 2, 3]}).json()
    assert r["raised_cents"] == 3000 and r["raised_updated_at"]
    assert client.get("/api/fundraisers").json()[0]["missing_cents"] == 2000
    # Not by hand while there's a raffle; a new price counts at once.
    assert admin_client.patch(url, json={"raised_cents": 100}).json()["raised_cents"] == 3000
    r = admin_client.patch(url, json={"raffle": RAFFLE | {"price_cents": 2000}}).json()
    assert r["raised_cents"] == 6000 and r["missing_cents"] == 0
    # Without the raffle, back to the hand-updated number.
    assert admin_client.patch(url, json={"raffle": None, "raised_cents": 100}).json()["raised_cents"] == 100


def test_raffle_buyers(admin_client, client):
    f = admin_client.post(
        "/api/admin/fundraisers", json={"type": "vaquinha", "title": "Rifa", "raffle": RAFFLE}
    ).json()
    url = f"/api/admin/fundraisers/{f['id']}"
    ana = {"name": " Ana ", "whatsapp": "(77) 99999-0001", "numbers": [20, 6, 6]}
    bia = {"name": "Bia", "numbers": [7]}
    r = admin_client.put(f"{url}/raffle/sales", json={"buyers": [ana, bia], "numbers": [1]})
    assert r.status_code == 200, r.text
    raffle = r.json()["raffle"]
    # A buyer's numbers count as sold, with the ones sold without a name.
    assert raffle["sold_numbers"] == [1, 6, 7, 20]
    assert raffle["buyers"] == [
        {"name": "Ana", "whatsapp": "5577999990001", "numbers": [6, 20]},
        {"name": "Bia", "whatsapp": None, "numbers": [7]},
    ]
    assert r.json()["raised_cents"] == 4000
    pub = client.get("/api/fundraisers").json()[0]["raffle"]
    assert pub["sold_numbers"] == [1, 6, 7, 20] and "buyers" not in pub
    # A number has one buyer at most, inside the raffle, and a buyer has a name.
    bia_too = bia | {"numbers": [6]}
    assert admin_client.put(f"{url}/raffle/sales", json={"buyers": [ana, bia_too]}).status_code == 409
    assert (
        admin_client.put(f"{url}/raffle/sales", json={"buyers": [bia | {"numbers": [301]}]}).status_code
        == 409
    )
    assert admin_client.put(f"{url}/raffle/sales", json={"buyers": [bia | {"name": " "}]}).status_code == 422
    assert (
        admin_client.put(f"{url}/raffle/sales", json={"buyers": [bia | {"numbers": []}]}).status_code == 422
    )
    # Editing the raffle keeps the buyers; a winner's buyer can be looked up.
    admin_client.post(f"{url}/raffle/close")
    r = admin_client.patch(
        url, json={"raffle": RAFFLE | {"prizes": [{"name": "Pizza", "winning_number": 20}]}}
    )
    assert r.status_code == 200, r.text
    assert [b["name"] for b in r.json()["raffle"]["buyers"]] == ["Ana", "Bia"]


def test_raffle_draw(admin_client, client):
    f = admin_client.post(
        "/api/admin/fundraisers", json={"type": "vaquinha", "title": "Rifa", "raffle": RAFFLE}
    ).json()
    url = f"/api/admin/fundraisers/{f['id']}"
    sales = {"buyers": [{"name": "Ana", "numbers": [6, 20]}], "numbers": [7]}
    assert admin_client.put(f"{url}/raffle/sales", json=sales).status_code == 200
    win = f"{url}/raffle/prizes/0/winner"
    # Sales first close: the public can't pick numbers any more.
    assert admin_client.put(win, json={"number": 20}).status_code == 409
    closed = admin_client.post(f"{url}/raffle/close").json()["raffle"]["sales_closed_at"]
    assert client.get("/api/fundraisers").json()[0]["raffle"]["sales_closed_at"] == closed
    # Closing again keeps the first time.
    assert admin_client.post(f"{url}/raffle/close").json()["raffle"]["sales_closed_at"] == closed
    # Prize by prize: a sold number that hasn't won yet.
    assert admin_client.put(win, json={"number": 8}).status_code == 409
    r = admin_client.put(win, json={"number": 20})
    assert r.status_code == 200 and r.json()["raffle"]["prizes"][0]["winning_number"] == 20
    assert admin_client.put(f"{url}/raffle/prizes/1/winner", json={"number": 20}).status_code == 409
    assert admin_client.put(f"{url}/raffle/prizes/2/winner", json={"number": 7}).status_code == 404
    assert admin_client.put(f"{url}/raffle/prizes/1/winner", json={"number": 7}).status_code == 200
    # Editing the raffle keeps the closing and the draw.
    prizes = [{"name": "Pizza", "winning_number": 20}, {"name": "Bolo de pote", "winning_number": 7}]
    r = admin_client.patch(url, json={"raffle": RAFFLE | {"prizes": prizes}}).json()["raffle"]
    assert r["sales_closed_at"] == closed and r["prizes"] == prizes
    # No reopening once a prize was drawn; undoing them allows it.
    assert admin_client.post(f"{url}/raffle/reopen").status_code == 409
    admin_client.put(win, json={"number": None})
    admin_client.put(f"{url}/raffle/prizes/1/winner", json={"number": None})
    r = admin_client.post(f"{url}/raffle/reopen")
    assert r.status_code == 200 and r.json()["raffle"]["sales_closed_at"] is None


def test_raffle_sales_are_final_once_closed(admin_client):
    f = admin_client.post(
        "/api/admin/fundraisers", json={"type": "vaquinha", "title": "Rifa", "raffle": RAFFLE}
    ).json()
    url = f"/api/admin/fundraisers/{f['id']}"
    ana = {"name": "Ana", "numbers": [6]}
    assert admin_client.put(f"{url}/raffle/sales", json={"buyers": [ana], "numbers": [7]}).status_code == 200
    admin_client.post(f"{url}/raffle/close")
    # No selling or freeing numbers after the close.
    more = {"buyers": [ana], "numbers": [7, 8]}
    assert admin_client.put(f"{url}/raffle/sales", json=more).status_code == 409
    assert admin_client.put(f"{url}/raffle/sales", json={"buyers": [ana]}).status_code == 409
    # A nameless number can still get a buyer, and names can be fixed.
    named = {"buyers": [ana | {"name": "Ana Souza"}, {"name": "Bia", "numbers": [7]}]}
    r = admin_client.put(f"{url}/raffle/sales", json=named)
    assert r.status_code == 200, r.text
    assert r.json()["raffle"]["sold_numbers"] == [6, 7]
    assert [b["name"] for b in r.json()["raffle"]["buyers"]] == ["Ana Souza", "Bia"]
    # Reopening allows sales again.
    admin_client.post(f"{url}/raffle/reopen")
    assert admin_client.put(f"{url}/raffle/sales", json=more).status_code == 200


def test_sales_total_must_fit_database(admin_client):
    raffle = RAFFLE | {"price_cents": 1_073_741_824}
    row = admin_client.post(
        "/api/admin/fundraisers", json={"title": "Test", "type": "food", "raffle": raffle}
    ).json()
    url = f"/api/admin/fundraisers/{row['id']}/raffle/sales"
    assert admin_client.put(url, json={"numbers": [1, 2]}).status_code == 422
    assert admin_client.put(url, json={"numbers": [1]}).status_code == 200


def test_pix_key_length(admin_client):
    for length, status in [(77, 200), (78, 422)]:
        assert admin_client.put("/api/admin/settings", json={"pix_key": "a" * length}).status_code == status
