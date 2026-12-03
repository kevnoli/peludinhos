import io

from PIL import Image


def new_animal(client, **overrides) -> dict:
    body = {
        "name": "Billi",
        "sex": "male",
        "species": "dog",
        "rescued_at": "2026-11-20",
        "current_location": "LT – Centro",
        "description": "Muito dócil.",
        "private_notes": "segredo",
    }
    body.update(overrides)
    r = client.post("/api/admin/animals", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def image_bytes(fmt: str = "JPEG", size=(2400, 1800), exif: bool = False) -> bytes:
    img = Image.new("RGB", size, (200, 120, 40))
    buf = io.BytesIO()
    kwargs = {}
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "SecretCam"  # Make
        ex[0x0112] = 6  # Orientation: rotate 90
        kwargs["exif"] = ex.tobytes()
    img.save(buf, fmt, **kwargs)
    return buf.getvalue()


def upload(client, animal_id, owner_kind="animal", data=None, caption=""):
    r = client.post(
        "/api/admin/photos",
        data={"owner_kind": owner_kind, "animal_id": animal_id, "caption": caption},
        files={"file": ("x.jpg", data or image_bytes(), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    return r.json()


def make_cpf(base: str) -> str:
    """A valid CPF from 9 digits."""
    digits = base
    for n in (9, 10):
        total = sum(int(d) * w for d, w in zip(digits, range(n + 1, 1, -1), strict=True))
        digits += str((total * 10) % 11 % 10)
    return digits


ADDRESS = {
    "street": "Rua A",
    "number": "10",
    "neighborhood": "Centro",
    "city": "Vitória da Conquista",
    "cep": "45000-000",
}


def new_person(client, name="Maria Souza", whatsapp="(77) 99999-0001", adopter=False, **extra) -> dict:
    body = {"full_name": name, "whatsapp": whatsapp, **extra}
    if adopter:
        body = {**ADDRESS, "cpf": make_cpf("529982247"), **body}
    r = client.post("/api/admin/people", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def adopt(client, animal_id, person_id, day="2026-11-30", **extra):
    return client.post(
        f"/api/admin/animals/{animal_id}/adoptions",
        json={"person_id": person_id, "adopted_at": day, "consent": True, **extra},
    )


def foster(client, animal_id, person_id, day="2026-11-25"):
    return client.post(
        f"/api/admin/animals/{animal_id}/foster", json={"person_id": person_id, "started_at": day}
    )
