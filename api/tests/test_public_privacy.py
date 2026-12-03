"""Launch criterion (spec §1): every public endpoint's JSON is compared with
an allowlist of keys and fails on any private field, private entry or
private file URL, including inside list summaries."""

from tests.helpers import new_animal, upload

PHOTO = {"id", "caption", "url", "thumb_url", "width", "height", "is_cover", "position"}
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
TRAITS = {"docile", "neutered", "dewormed", "deparasitized"}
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
    "animal",
    "status",
    "raised_updated_at",
    "closed_at",
    "created_at",
}
FUNDRAISER_ANIMAL = {"id", "slug", "name"}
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
    check(a["traits"], TRAITS, "traits")
    for p in a["photos"]:
        check_photo(p, "animal.photos")
    check_photo(a["cover"], "animal.cover")
    for r in a["open_requests"]:
        check(r, OPEN_REQUEST, "open_requests")
    if a["last_entry"]:
        check(a["last_entry"], LAST_ENTRY, "last_entry")


def test_public_responses_only_carry_allowlisted_keys(admin_client, client):
    a = new_animal(admin_client, private_notes=SECRET)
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
        json={"type": "vaquinha", "title": "Cirurgia", "goal_cents": 1000, "animal_id": a["id"]},
    ).json()
    admin_client.patch(f"/api/admin/fundraisers/{f['id']}", json={"raised_cents": 400})

    responses = []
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
    check(client.get("/api/settings/public").json(), SETTINGS, "settings")

    responses = [animals, detail, timeline, client.get("/api/fundraisers").json()]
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
        "/api/animals/{slug}/timeline",
        "/api/fundraisers",
        "/api/settings/public",
    ]
