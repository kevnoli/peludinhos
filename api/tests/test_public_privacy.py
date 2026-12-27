"""Launch criterion (spec §1): every public endpoint's JSON is compared with
an allowlist of keys and fails on any private field, private entry or
private file URL, including inside list summaries."""

from tests.helpers import adopt, image_bytes, new_animal, new_person, upload

PHOTO = {"id", "caption", "url", "thumb_url", "width", "height", "is_cover", "position", "is_pdf"}
ANIMAL = {
    "id",
    "slug",
    "name",
    "species",
    "sex",
    "age_estimate",
    "size",
    "traits",
    "fiv_felv",
    "found_location",
    "current_location",
    "description",
    "status",
    "rescued_at",
    "created_at",
    "updated_at",
    "photos",
    "cover",
    "open_requests",
    "last_entry",
}
OPEN_REQUEST = {"type", "title"}
LAST_ENTRY = {"type", "occurred_at"}
TIMELINE = {
    "id",
    "animal_id",
    "type",
    "text",
    "is_public",
    "occurred_at",
    "new_status",
    "photo",
    "created_at",
}
FUNDRAISER = {
    "id",
    "type",
    "title",
    "description",
    "goal_cents",
    "missing_cents",
    # Who answers for a request that isn't money: published on purpose, like the adoption contact.
    "contact_name",
    "contact_whatsapp",
    "animal",
    "status",
    "raised_updated_at",
    "closed_at",
    "created_at",
    "expenses",
    # Sold numbers are public on purpose, like the crossed-out numbers on the flyers.
    "raffle",
}
FUNDRAISER_ANIMAL = {"id", "slug", "name"}
RAFFLE = {"number_count", "price_cents", "prizes", "draw_at", "sold_numbers", "sales_closed_at"}
RAFFLE_PRIZE = {"name", "winning_number"}
EXPENSE = {
    "id",
    "category",
    "amount_cents",
    "description",
    "spent_at",
    "animal_id",
    "animal",
    "fundraiser_id",
    "receipt",
    "created_at",
    "updated_at",
}
BAZAAR_ITEM = {
    "id",
    "whatsapp",  # the item's public contact for "Tenho interesse", like the adoption contact
    "slug",
    "name",
    "description",
    "details",
    "price_cents",
    "status",
    "sold_at",
    "created_at",
    "updated_at",
    "photos",
    "cover",
}
REPORT = {"month", "total_cents", "by_category", "expenses", "rescues", "adoptions"}
SETTINGS = {
    "pix_key",
    "pix_holder",
    "pix_city",
    "adoption_contact_name",
    "adoption_contact_phone",
    "bazar_whatsapp",
    "instagram",
    "group_link",
}

SECRET = "SEGREDO-PRIVADO"


def check(obj, allowed: set[str], where: str):
    extra = set(obj) - allowed
    assert not extra, f"{where}: unexpected keys {extra}"


def check_photo(p, where):
    if p is None:
        return
    check(p, PHOTO, where)
    assert p["url"].startswith("/photos/") and p["thumb_url"].startswith("/photos/"), where


def check_animal(a):
    check(a, ANIMAL, "animal")
    assert all(isinstance(t, str) for t in a["traits"]), "traits"
    for p in a["photos"]:
        check_photo(p, "animal.photos")
    check_photo(a["cover"], "animal.cover")
    for r in a["open_requests"]:
        check(r, OPEN_REQUEST, "open_requests")
    if a["last_entry"]:
        check(a["last_entry"], LAST_ENTRY, "last_entry")


def check_expense(e):
    check(e, EXPENSE, "expense")
    if e["animal"]:
        check(e["animal"], FUNDRAISER_ANIMAL, "expense.animal")
    check_photo(e["receipt"], "expense.receipt")


def test_public_responses_only_carry_allowlisted_keys(admin_client, client):
    a = new_animal(admin_client, private_notes=SECRET, traits=["Calmo"])
    upload(admin_client, a["id"])
    hidden_photo = upload(admin_client, a["id"], owner_kind="timeline")
    admin_client.post(
        "/api/admin/timeline",
        json={
            "animal_id": a["id"],
            "occurred_at": "2026-12-01",
            "type": "vet",
            "text": SECRET,
            "is_public": False,
            "photo_id": hidden_photo["id"],
        },
    )
    shown_photo = upload(admin_client, a["id"], owner_kind="timeline")
    admin_client.post(
        "/api/admin/timeline",
        json={
            "animal_id": a["id"],
            "occurred_at": "2026-11-28",
            "type": "update",
            "text": "ok",
            "photo_id": shown_photo["id"],
        },
    )
    f = admin_client.post(
        "/api/admin/fundraisers",
        json={
            "type": "vaquinha",
            "title": "Cirurgia",
            "goal_cents": 1000,
            "animal_id": a["id"],
            "raffle": {"number_count": 10, "price_cents": 500, "prizes": [{"name": "Bolo"}]},
        },
    ).json()
    open_items = client.get("/api/fundraisers?status=open").json()
    assert len(open_items) == 1
    check(open_items[0], FUNDRAISER, "open fundraiser")
    animal = client.get("/api/animals").json()[0]
    assert animal["open_requests"] and animal["traits"]
    check_animal(animal)
    # Raffle buyers (name and WhatsApp) are admin only; the sold numbers are public.
    sales = {"numbers": [3], "buyers": [{"name": SECRET, "whatsapp": "77 99999-0001", "numbers": [5]}]}
    r = admin_client.put(f"/api/admin/fundraisers/{f['id']}/raffle/sales", json=sales)
    assert r.status_code == 200, r.text
    receipt = admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "receipt", "caption": SECRET},
        files={"file": ("receipt.jpg", image_bytes(size=(100, 100)), "image/jpeg")},
    ).json()
    expense = admin_client.post(
        "/api/admin/expenses",
        json={
            "category": "vet",
            "amount_cents": 1000,
            "spent_at": "2026-11-30",
            "animal_id": a["id"],
            "fundraiser_id": f["id"],
            "receipt_photo_id": receipt["id"],
        },
    )
    assert expense.status_code == 201, expense.text
    admin_client.post(f"/api/admin/fundraisers/{f['id']}/close")

    animals = client.get("/api/animals").json()
    for item in animals:
        check_animal(item)
    assert animals[0]["last_entry"]["type"] == "update"  # the newer entry is private
    detail = client.get(f"/api/animals/{a['slug']}").json()
    check_animal(detail)
    timeline = client.get(f"/api/animals/{a['slug']}/timeline").json()
    assert len(timeline) == 1
    for e in timeline:
        check(e, TIMELINE, "timeline")
        check_photo(e["photo"], "timeline.photo")
    for status in ("", "?status=open", "?status=closed", f"?animal={a['slug']}"):
        for item in client.get(f"/api/fundraisers{status}").json():
            check(item, FUNDRAISER, "fundraiser")
            check(item["animal"], FUNDRAISER_ANIMAL, "fundraiser.animal")
            check(item["raffle"], RAFFLE, "fundraiser.raffle")
            for p in item["raffle"]["prizes"]:
                check(p, RAFFLE_PRIZE, "fundraiser.raffle.prizes")
            for e in item["expenses"]:
                check_expense(e)
    months = client.get("/api/reports").json()
    assert months == ["2026-11"]
    assert adopt(admin_client, a["id"], new_person(admin_client, adopter=True)["id"]).status_code == 201
    report = client.get("/api/reports/2026-11").json()
    assert report["adoptions"]
    check(report, REPORT, "report")
    for entry in report["rescues"] + report["adoptions"]:
        check(entry, FUNDRAISER_ANIMAL, "report.animal")
    for category in report["by_category"]:
        check(category, {"category", "total_cents"}, "report.by_category")
    spending = client.get(f"/api/animals/{a['slug']}/expenses").json()
    check(spending, {"total_cents", "expenses"}, "animal expenses")
    assert len(report["expenses"]) == len(spending["expenses"]) == 1
    for e in report["expenses"] + spending["expenses"]:
        check_expense(e)
    check(client.get("/api/settings/public").json(), SETTINGS, "settings")
    check(client.get("/api/monitoring/health").json(), {"status", "release"}, "health")

    item = admin_client.post("/api/admin/bazaar", json={"name": "Coleira", "price_cents": 2500}).json()
    admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "bazaar", "bazaar_item_id": item["id"], "caption": "ok"},
        files={"file": ("x.jpg", image_bytes(size=(100, 100)), "image/jpeg")},
    )
    bazaar = client.get("/api/bazaar").json()
    bazaar_item = client.get(f"/api/bazaar/{item['slug']}").json()
    for entry in [*bazaar, bazaar_item]:
        check(entry, BAZAAR_ITEM, "bazaar item")
        for p in entry["photos"]:
            check_photo(p, "bazaar.photos")
        check_photo(entry["cover"], "bazaar.cover")

    responses = [
        animals,
        detail,
        timeline,
        client.get("/api/fundraisers").json(),
        report,
        spending,
        bazaar,
        bazaar_item,
    ]
    assert SECRET not in str(responses)
    assert "/api/admin/files" not in str(responses)
    assert "raised_cents" not in str(responses)


def test_every_public_route_is_covered():
    """A new public GET must be added to the test above."""
    from app.main import app

    paths = app.openapi()["paths"]
    public = sorted(
        path
        for path, ops in paths.items()
        if "get" in ops and not path.startswith(("/api/admin", "/api/auth"))
    )
    assert public == [
        "/api/animals",
        "/api/animals/{slug}",
        "/api/animals/{slug}/expenses",
        "/api/animals/{slug}/timeline",
        "/api/bazaar",
        "/api/bazaar/{slug}",
        "/api/fundraisers",
        "/api/monitoring/health",
        "/api/reports",
        "/api/reports/{month}",
        "/api/settings/public",
    ]
