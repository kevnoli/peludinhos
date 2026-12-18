import io
import uuid
from datetime import UTC, datetime

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject, TextStringObject

from app.models.expense import Expense
from tests.helpers import adopt, image_bytes, new_animal, new_person

EXPENSES = "/api/admin/expenses"
REPORT = "/api/reports/2026-12"


def create_expense(client, **fields):
    body = {"spent_at": "2026-12-31", "category": "vet", "amount_cents": 900, **fields}
    response = client.post(EXPENSES, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def pdf_bytes(password: str | None = None) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(200, 100)
    writer.add_metadata({"/Author": "Fulano de Tal", "/Producer": "Banco Exemplo"})
    writer.root_object[NameObject("/OpenAction")] = DictionaryObject(
        {NameObject("/S"): NameObject("/JavaScript"), NameObject("/JS"): TextStringObject("app.alert(1)")}
    )
    if password is not None:
        writer.encrypt(user_password=password, owner_password="dono")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


PDF = pdf_bytes()


def upload_receipt(client, pdf: bytes | None = None):
    file = (
        ("recibo.pdf", pdf, "application/pdf")
        if pdf
        else ("recibo.jpg", image_bytes(size=(120, 90)), "image/jpeg")
    )
    response = client.post("/api/admin/photos", data={"owner_kind": "receipt"}, files={"file": file})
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


def test_pdf_receipt_follows_expense(admin_client, client, media_dir):
    receipt = upload_receipt(admin_client, pdf=PDF)
    assert receipt["is_pdf"] is True
    assert receipt["url"] == f"/api/admin/files/{receipt['id']}"
    private = admin_client.get(receipt["url"])
    assert private.headers["content-type"] == "application/pdf"
    stored = private.content
    assert b"Fulano" not in stored and b"Banco Exemplo" not in stored and b"alert" not in stored
    assert len(PdfReader(io.BytesIO(stored)).pages) == 1
    assert client.get(receipt["url"]).status_code == 401

    expense = create_expense(admin_client, receipt_photo_id=receipt["id"])
    url = f"{EXPENSES}/{expense['id']}"
    assert client.get(REPORT).json()["expenses"][0]["receipt"] is None
    published = admin_client.patch(url, json={"receipt_public": True}).json()["receipt"]
    filename = published["url"].removeprefix("/photos/")
    assert filename.endswith(".pdf") and published["thumb_url"] == published["url"]
    assert (media_dir / "public" / filename).read_bytes() == stored
    public = client.get(REPORT).json()["expenses"][0]["receipt"]
    assert public["url"] == published["url"] and public["is_pdf"] is True

    assert admin_client.delete(url).status_code == 204
    assert (media_dir / "private" / filename).is_file()
    assert not (media_dir / "public" / filename).exists()


def test_pdf_only_for_receipts(admin_client):
    animal = new_animal(admin_client)
    response = admin_client.post(
        "/api/admin/photos",
        data={"owner_kind": "animal", "animal_id": animal["id"]},
        files={"file": ("x.pdf", PDF, "application/pdf")},
    )
    assert response.status_code == 422
    assert "recibos" in response.json()["detail"]
    bad = admin_client.post(
        "/api/admin/photos", data={"owner_kind": "receipt"}, files={"file": ("x.txt", b"oi", "text/plain")}
    )
    assert bad.status_code == 422
    assert "PDF" in bad.json()["detail"]
    for data, message in ((b"%PDF-1.4 quebrado", "ler o PDF"), (pdf_bytes("1234"), "senha")):
        response = admin_client.post(
            "/api/admin/photos",
            data={"owner_kind": "receipt"},
            files={"file": ("r.pdf", data, "application/pdf")},
        )
        assert response.status_code == 422 and message in response.json()["detail"], response.text
    # A bank PDF locked only against editing opens with an empty password.
    unlocked = upload_receipt(admin_client, pdf=pdf_bytes(password=""))
    assert unlocked["is_pdf"] is True


def pdf_text(client, month="2026-12") -> tuple[str, int]:
    response = client.get(f"/api/admin/reports/{month}/pdf")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert f"prestacao-de-contas-{month}.pdf" in response.headers["content-disposition"]
    reader = PdfReader(io.BytesIO(response.content))
    return "\n".join(page.extract_text() for page in reader.pages), len(reader.pages)


def test_report_pdf_is_admin_only(client):
    assert client.get("/api/admin/reports/2026-12/pdf").status_code == 401


def test_report_pdf_lists_every_expense_and_marks_only_public_receipts(admin_client):
    animal = new_animal(admin_client, name="Pipoca")
    create_expense(admin_client, description="Consulta de rotina", amount_cents=15000, animal_id=animal["id"])
    private = upload_receipt(admin_client)
    create_expense(admin_client, category="food", amount_cents=13990, receipt_photo_id=private["id"])

    text, pages = pdf_text(admin_client)
    assert pages == 1
    assert "Dezembro de 2026" in text
    assert "Consulta de rotina" in text and "Pipoca" in text
    assert "Ração" in text  # an expense without a description shows its category
    assert "R$ 289,90" in text  # the total
    assert "Recibo público" not in text  # a private receipt is not marked

    public = upload_receipt(admin_client)
    expense = create_expense(admin_client, amount_cents=500, receipt_photo_id=public["id"])
    assert admin_client.patch(f"{EXPENSES}/{expense['id']}", json={"receipt_public": True}).status_code == 200
    text, _ = pdf_text(admin_client)
    assert "Recibo público" in text
    # The footer's address and the paperclip are links: the report page and the receipt itself.
    reader = PdfReader(io.BytesIO(admin_client.get("/api/admin/reports/2026-12/pdf").content))
    uris = {a.get_object()["/A"]["/URI"] for a in reader.pages[0].get("/Annots", [])}
    receipt_url = admin_client.get(f"{EXPENSES}/{expense['id']}").json()["receipt"]["url"]
    assert any(u.endswith("/prestacao-de-contas/2026-12") and "://" in u for u in uris)
    assert any(u.endswith(receipt_url) and "://" in u for u in uris)


def test_report_pdf_breaks_long_months_into_pages(admin_client):
    for i in range(60):
        create_expense(admin_client, description=f"Gasto {i:02d}", amount_cents=100 + i)
    text, pages = pdf_text(admin_client)
    assert pages > 1
    assert all(f"Gasto {i:02d}" in text for i in range(60))
    assert f"Página {pages} de {pages}" in text


def test_report_pdf_of_an_empty_month(admin_client):
    text, pages = pdf_text(admin_client, "2026-01")
    assert pages == 1 and "Nenhum gasto neste mês." in text
    assert admin_client.get("/api/admin/reports/2026-13/pdf").status_code == 422
