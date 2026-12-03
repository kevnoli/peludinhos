import uuid
from datetime import UTC, datetime

from app.models.expense import Expense
from tests.helpers import adopt, image_bytes, new_animal, new_person

EXPENSES = "/api/admin/expenses"
REPORT = "/api/reports/2026-12"


def create_expense(client, **fields):
    body = {"spent_at": "2026-12-31", "category": "vet", "amount_cents": 900, **fields}
    response = client.post(EXPENSES, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def upload_receipt(client):
    response = client.post(
        "/api/admin/photos",
        data={"owner_kind": "receipt"},
        files={"file": ("recibo.jpg", image_bytes(size=(120, 90)), "image/jpeg")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_report_uses_bahia_months_and_keeps_returned_adoptions(admin_client, client, session):
    animal = new_animal(admin_client, rescued_at="2026-10-25")
    adopter = new_person(admin_client, adopter=True)
    adoption = adopt(admin_client, animal["id"], adopter["id"], day="2026-11-30").json()
    foster = new_person(admin_client, name="LT", whatsapp="77911112222")
    response = admin_client.post(
        f"/api/admin/adoptions/{adoption['id']}/return",
        json={"returned_at": "2026-12-01", "foster_person_id": foster["id"]},
    )
    assert response.status_code == 200, response.text

    expense = create_expense(admin_client, animal_id=animal["id"])
    create_expense(admin_client, category="food", amount_cents=500)
    create_expense(admin_client, spent_at="2027-01-01", amount_cents=800)
    removed = create_expense(admin_client, spent_at="2026-09-01", amount_cents=300)
    assert admin_client.delete(f"{EXPENSES}/{removed['id']}").status_code == 204
    assert expense["spent_at"] == "2026-12-31T15:00:00Z"
    # Older data can contain a time other than local noon.
    row = session.get_one(Expense, uuid.UUID(expense["id"]))
    row.spent_at = datetime(2027, 1, 1, 2, 59, tzinfo=UTC)
    session.commit()

    months = client.get("/api/reports").json()
    assert months == ["2027-01", "2026-12", "2026-11", "2026-10"]
    report = client.get(REPORT).json()
    assert report == admin_client.get(REPORT).json()
    assert report["total_cents"] == 1400
    assert report["by_category"] == [
        {"category": "vet", "total_cents": 900},
        {"category": "food", "total_cents": 500},
    ]
    assert report["expenses"][0]["id"] == expense["id"]
    assert client.get("/api/reports/2027-01").json()["total_cents"] == 800
    assert client.get("/api/reports/2026-11").json()["adoptions"] == [
        {"id": animal["id"], "name": animal["name"], "slug": animal["slug"]}
    ]
    assert admin_client.delete(f"/api/admin/adoptions/{adoption['id']}").status_code == 204
    assert client.get("/api/reports/2026-11").json()["adoptions"] == []
    assert "2026-11" not in client.get("/api/reports").json()
    for month in ("2026-2", "2026-13", "0000-12"):
        assert client.get(f"/api/reports/{month}").status_code == 422
    assert client.get("/api/reports/9999-12").json()["total_cents"] == 0


def test_expenses_survive_deleted_animal_and_fundraiser(admin_client, client):
    animal = new_animal(admin_client)
    fund = admin_client.post(
        "/api/admin/fundraisers",
        json={"type": "vaquinha", "title": "Cirurgia", "goal_cents": 2000, "animal_id": animal["id"]},
    ).json()
    expense = create_expense(admin_client, animal_id=animal["id"], fundraiser_id=fund["id"])
    fund_url = f"/api/admin/fundraisers/{fund['id']}"
    expense_url = f"{EXPENSES}/{expense['id']}"
    animal_url = f"/api/admin/animals/{animal['id']}"
    public_sums = f"/api/animals/{animal['slug']}/expenses"

    assert client.get(EXPENSES).status_code == 401
    assert admin_client.patch(expense_url, json={"amount_cents": None}).status_code == 422
    assert admin_client.patch(expense_url, json={"amount_cents": 1500}).json()["amount_cents"] == 1500
    assert admin_client.get(expense_url).json() == admin_client.get(EXPENSES).json()[0]
    assert client.get(public_sums).json()["total_cents"] == 1500
    assert client.get("/api/fundraisers").json()[0]["expenses"] == []
    assert admin_client.post(f"{fund_url}/close").status_code == 200
    assert client.get("/api/fundraisers?status=closed").json()[0]["expenses"][0]["id"] == expense["id"]

    assert admin_client.delete(animal_url).status_code == 204
    report = client.get(REPORT).json()
    assert report["total_cents"] == 1500
    assert report["expenses"][0]["animal_id"] is None
    assert report["expenses"][0]["fundraiser_id"] is None
    assert client.get(public_sums).status_code == 404
    assert admin_client.delete(expense_url).status_code == 204
    assert admin_client.post(f"{expense_url}/restore").status_code == 200

    assert admin_client.post(f"{animal_url}/restore").status_code == 200
    assert client.get(public_sums).json()["expenses"][0]["id"] == expense["id"]
    assert admin_client.delete(fund_url).status_code == 204
    assert client.get(REPORT).json()["expenses"][0]["fundraiser_id"] is None


def test_receipt_privacy_and_restore_follow_expense(admin_client, client, media_dir):
    receipt = upload_receipt(admin_client)
    photo_url = f"/api/admin/photos/{receipt['id']}"
    expense = create_expense(admin_client, receipt_photo_id=receipt["id"])
    url = f"{EXPENSES}/{expense['id']}"
    assert expense["receipt"]["url"] == receipt["url"]
    assert client.get(receipt["url"]).status_code == 401
    assert admin_client.get(receipt["url"]).headers["Cache-Control"] == "no-store"
    assert client.get(REPORT).json()["expenses"][0]["receipt"] is None
    body = {"category": "food", "amount_cents": 200, "receipt_photo_id": receipt["id"]}
    assert admin_client.post(EXPENSES, json=body).status_code == 409

    published = admin_client.patch(url, json={"receipt_public": True}).json()["receipt"]
    filename = published["url"].split("/")[-1]
    assert (media_dir / "public" / filename).is_file()
    assert client.get(REPORT).json()["expenses"][0]["receipt"]["url"] == published["url"]
    assert admin_client.patch(url, json={"receipt_public": False}).status_code == 200
    assert (media_dir / "private" / filename).is_file()
    assert not (media_dir / "public" / filename).exists()
    assert client.get(REPORT).json()["expenses"][0]["receipt"] is None

    assert admin_client.patch(url, json={"receipt_public": True}).status_code == 200
    assert admin_client.delete(url).status_code == 204
    assert not (media_dir / "public" / filename).exists()
    assert [(e["entity"], e["id"]) for e in admin_client.get("/api/admin/trash").json()] == [
        ("expense", expense["id"])
    ]
    assert admin_client.post(f"{photo_url}/restore").status_code == 409
    assert admin_client.post(f"{url}/restore").status_code == 200
    assert (media_dir / "public" / filename).is_file()

    replacement = upload_receipt(admin_client)
    updated = admin_client.patch(url, json={"receipt_photo_id": replacement["id"]}).json()
    assert updated["receipt_public"] is False
    assert updated["receipt"]["url"] == replacement["url"]
    assert not (media_dir / "public" / filename).exists()
    assert admin_client.post(f"{photo_url}/restore").json()["is_public"] is False
