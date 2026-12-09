"""Link previews (spec §9): WhatsApp doesn't run JavaScript, so nginx sends
/animais/{slug} and /bazar/{slug} here and gets the built index.html with
that page's og: tags. Unknown or deleted slugs get the static index.html
unchanged, with a 404 so search engines don't keep them."""

import re
from functools import lru_cache
from html import escape
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlmodel import col, select

from app.config import config
from app.db import SessionDep
from app.models.animal import Animal
from app.models.bazaar import BazaarItem, BazaarStatus
from app.models.photo import Photo, PhotoOwnerKind
from app.photos import og_url, should_be_public
from app.queries import gallery

router = APIRouter(tags=["preview"])

_OG_TAG = re.compile(r'\s*<meta\s+property="og:(?:title|description|image|url)"[^>]*>', re.S)
_TITLE = re.compile(r"<title>.*?</title>", re.S)
FALLBACK_IMAGE = "/og-logo.jpg"  # 1200px JPEG of the horizontal logo, made by the build


@lru_cache(maxsize=2)
def _read_index(path: Path, mtime: float) -> str:
    return path.read_text(encoding="utf-8")


def index_html() -> str:
    path = config.index_html
    try:
        return _read_index(path, path.stat().st_mtime)
    except FileNotFoundError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "index.html ausente") from e


def _summary(text: str, limit: int = 200) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def with_og_tags(html: str, *, title: str, description: str, image: str, url: str) -> str:
    tags = "".join(
        f'\n    <meta property="og:{key}" content="{escape(value, quote=True)}" />'
        for key, value in (("title", title), ("description", description), ("image", image), ("url", url))
    )
    html = _OG_TAG.sub("", html)
    html = _TITLE.sub(f"<title>{escape(title)}</title>", html, count=1)
    return html.replace("</head>", f"{tags}\n  </head>", 1)


@router.get("/animais/{slug}", response_class=HTMLResponse, include_in_schema=False)
def animal_preview(slug: str, session: SessionDep):
    html = index_html()
    headers = {"Cache-Control": "no-store"}
    animal = session.exec(select(Animal).where(Animal.slug == slug)).first()
    if animal is None:
        return HTMLResponse(html, status_code=status.HTTP_404_NOT_FOUND, headers=headers)
    base = config.public_base_url.rstrip("/")
    photos = gallery(session, [animal.id]).get(animal.id, [])
    cover = next((p for p in photos if p.is_cover), photos[0] if photos else None)
    html = with_og_tags(
        html,
        title=f"{animal.name} · Peludinhos",
        description=_summary(animal.description) or f"Conheça {animal.name} na Peludinhos.",
        image=og_url(cover) if cover else base + FALLBACK_IMAGE,
        url=f"{base}/animais/{animal.slug}",
    )
    return HTMLResponse(html, headers=headers)


@router.get("/bazar/{slug}", response_class=HTMLResponse, include_in_schema=False)
def bazaar_preview(slug: str, session: SessionDep):
    html = index_html()
    headers = {"Cache-Control": "no-store"}
    item = session.exec(select(BazaarItem).where(BazaarItem.slug == slug)).first()
    if item is None:
        return HTMLResponse(html, status_code=status.HTTP_404_NOT_FOUND, headers=headers)
    base = config.public_base_url.rstrip("/")
    photos = [
        p
        for p in session.exec(
            select(Photo)
            .where(Photo.bazaar_item_id == item.id, Photo.owner_kind == PhotoOwnerKind.bazaar)
            .order_by(col(Photo.position).asc().nulls_last(), col(Photo.created_at))
        )
        if should_be_public(p)
    ]
    cover = next((p for p in photos if p.is_cover), photos[0] if photos else None)
    if item.status == BazaarStatus.sold:
        label = "Vendido"
    else:
        label = money(item.price_cents) if item.price_cents else "Preço a combinar"
    summary = _summary(item.description) or "A renda do bazar ajuda os peludinhos."
    html = with_og_tags(
        html,
        title=f"{item.name} · Bazar dos Peludinhos",
        description=f"{label} · {summary}",
        image=og_url(cover) if cover else base + FALLBACK_IMAGE,
        url=f"{base}/bazar/{item.slug}",
    )
    return HTMLResponse(html, headers=headers)


def money(cents: int) -> str:
    """R$ 1.234,56, as the app shows it."""
    whole, frac = divmod(cents, 100)
    return f"R$ {whole:,}".replace(",", ".") + f",{frac:02d}"
