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
