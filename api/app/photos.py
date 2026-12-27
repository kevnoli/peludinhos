"""Photo processing and storage (spec §9).

Files of a photo live in media_dir/public (served by nginx as /photos) only
while the photo is live and public; otherwise in media_dir/private. The
folder follows the photo's state automatically: on commit, withdrawn photos
move to private *before* the transaction commits, published ones move to
public *after* it. `reconcile()` fixes anything left in the wrong place.
"""

import io
import os
import re
import shutil
import uuid
import warnings
from contextlib import ExitStack
from pathlib import Path
from typing import cast

import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PyPdfError
from pypdf.generic import NameObject
from sqlalchemy import event, inspect
from sqlmodel import Session, select

from app import cloudflare
from app.config import config
from app.db import INCLUDE_DELETED
from app.media_lock import media_lock
from app.models.photo import Photo, PhotoAdminRead, PhotoRead

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = 50_000_000

ACCEPTED_FORMATS = {"JPEG", "PNG", "WEBP", "HEIF"}
# variant -> (file suffix, long edge, format)
VARIANTS = {
    "1600": (".webp", 1600, "WEBP"),
    "480": ("_480.webp", 480, "WEBP"),
    "og": (".jpg", 1200, "JPEG"),
}
PDF_SUFFIX = ".pdf"
MEDIA_FILENAME = re.compile(r"([0-9a-f]{32})(?:\.webp|_480\.webp|\.jpg|\.pdf)")


def public_dir() -> Path:
    return config.media_dir / "public"


def private_dir() -> Path:
    return config.media_dir / "private"


def ensure_dirs() -> None:
    public_dir().mkdir(parents=True, exist_ok=True)
    private_dir().mkdir(parents=True, exist_ok=True)


def file_names(path: str) -> list[str]:
    """Every file a photo may have; a PDF receipt has only the last one."""
    return [path + suffix for suffix, _, _ in VARIANTS.values()] + [path + PDF_SUFFIX]


class BadImage(ValueError):
    pass


def decode_image(data: bytes) -> Image.Image:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
            fmt = image.format
            image.load()
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
    ) as e:
        raise BadImage("Arquivo não é uma imagem válida (JPEG, PNG, WebP ou HEIC).") from e
    if fmt not in ACCEPTED_FORMATS:
        raise BadImage("Formato não aceito. Use JPEG, PNG, WebP ou HEIC.")
    return image


def process_upload(data: bytes) -> tuple[str, int, int]:
    """Validate by content, apply EXIF rotation, strip metadata and write the
    three variants to the private folder. Returns (path, width, height) of
    the 1600px version. The original is not kept."""
    image = decode_image(data)
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        flat = Image.new("RGB", image.size, (255, 255, 255))
        flat.paste(image, mask=image.getchannel("A"))
        image = flat
    else:
        image = image.convert("RGB")
    # A fresh image carries no EXIF/XMP/ICC from the upload.
    clean = Image.new("RGB", image.size)
    clean.paste(image)

    ensure_dirs()
    path = uuid.uuid4().hex
    width = height = 0
    with media_lock():
        for variant, (suffix, edge, out_fmt) in VARIANTS.items():
            img = clean.copy()
            img.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            options = (
                {"quality": 82, "method": 4}
                if out_fmt == "WEBP"
                else {"quality": 85, "optimize": True, "progressive": True}
            )
            img.save(private_dir() / (path + suffix), out_fmt, **options)
            if variant == "1600":
                width, height = img.size
    return path, width, height


def is_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF-")


# Catalog and page entries dropped from a receipt: XMP metadata, editor data and
# anything that runs when the file opens. Pages, fonts and images stay.
_PDF_ROOT_DROP = ("/Metadata", "/PieceInfo", "/OpenAction", "/AA", "/Names", "/AcroForm")
_PDF_PAGE_DROP = ("/Metadata", "/PieceInfo", "/AA")


def clean_pdf(data: bytes) -> bytes:
    """Rewrite a PDF without its document info (author, creator...), XMP
    metadata, scripts or form fields. Encrypted files open only with an
    empty password (banks lock editing, not reading) and are saved unlocked."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise BadImage("PDF protegido por senha. Envie o PDF sem senha ou uma foto do recibo.")
        writer = PdfWriter(clone_from=reader)
        writer.metadata = None
        root = writer.root_object
        for key in _PDF_ROOT_DROP:
            root.pop(NameObject(key), None)
        for page in writer.pages:
            for key in _PDF_PAGE_DROP:
                page.pop(NameObject(key), None)
        if not writer.pages:
            raise BadImage("O PDF não tem páginas.")
        out = io.BytesIO()
        writer.write(out)
    except BadImage:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, OSError, RecursionError) as e:
        raise BadImage("Não foi possível ler o PDF.") from e
    return out.getvalue()


def store_pdf(data: bytes) -> str:
    """Write a PDF receipt, without metadata, to the private folder. Returns its path."""
    clean = clean_pdf(data)
    ensure_dirs()
    path = uuid.uuid4().hex
    with media_lock():
        (private_dir() / (path + PDF_SUFFIX)).write_bytes(clean)
    return path


def should_be_public(photo: Photo) -> bool:
    # Deleting an owner stamps its photos too (spec §8), and timeline/receipt
    # photos copy their owner's visibility into is_public.
    return photo.deleted_at is None and photo.is_public


def _move_files(path: str, *, to_public: bool) -> None:
    src, dst = (private_dir(), public_dir()) if to_public else (public_dir(), private_dir())
    dst.mkdir(parents=True, exist_ok=True)
    for name in file_names(path):
        if (src / name).exists():
            shutil.move(src / name, dst / name)


def locate(path: str, suffix: str) -> Path | None:
    for folder in (private_dir(), public_dir()):
        candidate = folder / (path + suffix)
        if candidate.exists():
            return candidate
    return None


def _listed(folder: Path) -> set[str]:
    """The folder's file names. Only a missing folder counts as empty: any other
    error must stop the job, not make it look like there is nothing to fix."""
    try:
        return set(os.listdir(folder))
    except FileNotFoundError:
        return set()


def reconcile(session: Session) -> int:
    """Move every photo's files to the folder its state says. Returns how many moved."""
    moved = 0
    with media_lock():
        columns = select(Photo.path, Photo.is_public, Photo.deleted_at)
        rows = session.exec(columns.execution_options(**INCLUDE_DELETED)).all()
        in_public, in_private = _listed(public_dir()), _listed(private_dir())
        known: dict[str, bool] = {}
        for row in rows:
            photo = cast(Photo, row)  # has the columns should_be_public reads
            want_public = known[photo.path] = should_be_public(photo)
            wrong, listed = (private_dir(), in_private) if want_public else (public_dir(), in_public)
            names = file_names(photo.path)
            if not listed.isdisjoint(names) and any((wrong / n).exists() for n in names):
                _move_files(photo.path, to_public=want_public)
                cloudflare.queue(session, photo.path)
                moved += 1
        # List again, for files that reached the public folder since. The file
        # snapshot can also contain a photo uploaded after the database dump.
        withdraw = {
            match[1]
            for name in _listed(public_dir())
            if (match := MEDIA_FILENAME.fullmatch(name))
            and not known.get(match[1])
            and (match[1] not in known or (public_dir() / name).exists())
        }
        for path in withdraw:
            _move_files(path, to_public=False)
            cloudflare.queue(session, path)
            moved += 1
    return moved


# --- keep files in step with commits ---------------------------------------

_TOUCHED = "touched_photos"
_PUBLISH = "publish_after_commit"
_LOCK = "media_commit_lock"
_PURGE = "purge_after_commit"


@event.listens_for(Session, "before_flush")
def _track(session: Session, _ctx, _instances) -> None:
    touched = session.info.setdefault(_TOUCHED, {})
    for photo in session.new:
        if isinstance(photo, Photo) and should_be_public(photo):
            touched[photo.id] = photo
    for photo in session.dirty:
        if isinstance(photo, Photo):
            attrs = inspect(photo).attrs
            if attrs.is_public.history.has_changes() or attrs.deleted_at.history.has_changes():
                touched[photo.id] = photo


@event.listens_for(Session, "before_commit")
def _withdraw_before_commit(session: Session) -> None:
    session.flush()
    touched = session.info.pop(_TOUCHED, {})
    if not touched:
        return
    stack = ExitStack()
    stack.enter_context(media_lock())
    session.info[_LOCK] = stack
    publish: list[str] = []
    for photo in touched.values():
        if should_be_public(photo):
            publish.append(photo.path)
        else:
            _move_files(photo.path, to_public=False)
        cloudflare.queue(session, photo.path)
    session.info[_PUBLISH] = publish
    session.info[_PURGE] = cloudflare.enabled()


@event.listens_for(Session, "after_commit")
def _publish_after_commit(session: Session) -> None:
    try:
        for path in session.info.pop(_PUBLISH, []):
            _move_files(path, to_public=True)
        if session.info.pop(_PURGE, False):
            session.info["purge_committed"] = True
    finally:
        _release_lock(session)


def _release_lock(session: Session) -> None:
    if stack := session.info.pop(_LOCK, None):
        stack.close()


@event.listens_for(Session, "after_rollback")
def _forget(session: Session) -> None:
    session.info.pop(_TOUCHED, None)
    session.info.pop(_PUBLISH, None)
    session.info.pop(_PURGE, None)
    _release_lock(session)


@event.listens_for(Session, "after_transaction_end")
def _release_on_close(session: Session, transaction) -> None:
    if transaction.parent is None:
        _release_lock(session)


# --- response models --------------------------------------------------------


def _public_urls(photo: Photo) -> tuple[str, str]:
    if photo.is_pdf:
        url = f"/photos/{photo.path}{PDF_SUFFIX}"
        return url, url
    return f"/photos/{photo.path}.webp", f"/photos/{photo.path}_480.webp"


def _photo_fields(photo: Photo, url: str, thumb: str) -> dict:
    return dict(
        id=photo.id,
        caption=photo.caption,
        url=url,
        thumb_url=thumb,
        width=photo.width,
        height=photo.height,
        is_cover=photo.is_cover,
        position=photo.position,
        is_pdf=photo.is_pdf,
    )


def photo_read(photo: Photo) -> PhotoRead:
    url, thumb = _public_urls(photo)
    return PhotoRead(
        **_photo_fields(photo, url, thumb),
    )


def photo_admin_read(photo: Photo) -> PhotoAdminRead:
    """Admin always gets URLs that work, public or not."""
    if should_be_public(photo):
        url, thumb = _public_urls(photo)
    elif photo.is_pdf:
        url = thumb = f"/api/admin/files/{photo.id}"
    else:
        url, thumb = f"/api/admin/files/{photo.id}?v=1600", f"/api/admin/files/{photo.id}?v=480"
    return PhotoAdminRead(
        **_photo_fields(photo, url, thumb),
        owner_kind=photo.owner_kind,
        animal_id=photo.animal_id,
        bazaar_item_id=photo.bazaar_item_id,
        is_public=photo.is_public,
    )


def og_url(photo: Photo) -> str:
    return f"{config.public_base_url.rstrip('/')}/photos/{photo.path}.jpg"
