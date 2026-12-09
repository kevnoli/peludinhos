import pytest

from tests.helpers import new_animal, upload

INDEX = """<!doctype html>
<html lang="pt-BR">
  <head>
    <title>Peludinhos | Causa Animal</title>
    <meta property="og:title" content="Peludinhos | Causa Animal" />
    <meta
      property="og:image"
      content="/favicon.png"
    />
  </head>
  <body><div id="app"></div></body>
</html>
"""


@pytest.fixture(autouse=True)
def index_file(media_dir):
    (media_dir / "index.html").write_text(INDEX)


def test_animal_preview_tags(admin_client, client):
    a = new_animal(admin_client, description='Dócil & "brincalhão"')
    r = client.get("/animais/billi")
    assert r.headers["cache-control"] == "no-store"
    html = r.text
    assert '<meta property="og:title" content="Billi · Peludinhos" />' in html
    assert 'content="Dócil &amp; &quot;brincalhão&quot;"' in html
    assert 'content="https://peludinhos.test/og-logo.jpg"' in html
    assert "/favicon.png" not in html
    assert html.count('property="og:image"') == 1
    p = upload(admin_client, a["id"])
    path = p["url"].removeprefix("/photos/").removesuffix(".webp")
    assert f'content="https://peludinhos.test/photos/{path}.jpg"' in client.get("/animais/billi").text


def test_unknown_or_deleted_slug_gets_static_index(admin_client, client):
    a = new_animal(admin_client)
    admin_client.delete(f"/api/admin/animals/{a['id']}")
    r = client.get("/animais/billi")
    assert r.status_code == 404 and r.text == INDEX
    r = client.get("/animais/nada")
    assert r.status_code == 404 and r.text == INDEX and r.headers["cache-control"] == "no-store"


def test_bazaar_preview_tags(admin_client, client):
    item = admin_client.post(
        "/api/admin/bazaar", json={"name": "Coleira", "price_cents": 123456, "description": "Couro"}
    ).json()
    html = client.get("/bazar/coleira").text
    assert '<meta property="og:title" content="Coleira · Bazar dos Peludinhos" />' in html
    assert 'content="R$ 1.234,56 · Couro"' in html
    assert 'content="https://peludinhos.test/og-logo.jpg"' in html
    assert 'content="https://peludinhos.test/bazar/coleira"' in html
    admin_client.patch(f"/api/admin/bazaar/{item['id']}", json={"status": "sold"})
    assert 'content="Vendido · Couro"' in client.get("/bazar/coleira").text
    admin_client.delete(f"/api/admin/bazaar/{item['id']}")
    r = client.get("/bazar/coleira")
    assert r.status_code == 404 and r.text == INDEX
