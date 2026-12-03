"""Photo processing and storage (spec §9).

Files of a photo live in media_dir/public (served by nginx as /photos) only
while the photo is live and public; otherwise in media_dir/private. The
folder follows the photo's state automatically: on commit, withdrawn photos
move to private *before* the transaction commits, published ones move to
public *after* it. `reconcile()` fixes anything left in the wrong place.
"""

import io
import shutil
import uuid
import warnings
from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import event
from sqlmodel import Session, select

from app.config import config
from app.db import INCLUDE_DELETED
from app.models.photo import Photo, PhotoAdminRead, PhotoRead

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = 50_000_000

ACCEPTED_FORMATS = {"JPEG", "PNG", "WEBP", "HEIF"}
# variant -> (file suffix, long edge, format)
VARIANTS = {
    "1600": ("." + "webp", 1600, "WEBP"),
    "480": ("_480.webp", 480, "WEBP"),
    "og": (".jpg", 1200, "JPEG"),
}


def public_dir() -> Path:
    return config.media_dir / "public"


def private_dir() -> Path:
    return config.media_dir / "private"


def ensure_dirs() -> None:
    public_dir().mkdir(parents=True, exist_ok=True)
    private_dir().mkdir(parents=True, exist_ok=True)


def file_names(path: str) -> list[str]:
    return [path + suffix for suffix, _, _ in VARIANTS.values()]


class BadImage(ValueError):
    pass


def process_upload(data: bytes) -> tuple[str, int, int]:
    """Validate by content, apply EXIF rotation, strip metadata and write the
    three variants to the private folder. Returns (path, width, height) of
    the 1600px version. The original is not kept."""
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


def should_be_public(photo: Photo) -> bool:
    # Deleting an owner stamps its photos too (spec §8), and timeline/receipt
    # photos copy their owner's visibility into is_public.
    return photo.deleted_at is None and photo.is_public


def move_files(path: str, *, to_public: bool) -> None:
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


def delete_files(path: str) -> None:
    for folder in (private_dir(), public_dir()):
        for name in file_names(path):
            (folder / name).unlink(missing_ok=True)


def reconcile(session: Session) -> int:
    """Move every photo's files to the folder its state says. Returns how many moved."""
    moved = 0
    for photo in session.exec(select(Photo).execution_options(**INCLUDE_DELETED)):
        want_public = should_be_public(photo)
        wrong = public_dir() if not want_public else private_dir()
        if any((wrong / n).exists() for n in file_names(photo.path)):
            move_files(photo.path, to_public=want_public)
            moved += 1
    return moved


# --- keep files in step with commits ---------------------------------------

_TOUCHED = "touched_photos"
_PUBLISH = "publish_after_commit"


@event.listens_for(Session, "before_flush")
def _track(session: Session, _ctx, _instances) -> None:
    touched = session.info.setdefault(_TOUCHED, {})
    for obj in (*session.new, *session.dirty):
        if isinstance(obj, Photo):
            touched[obj.id] = obj


@event.listens_for(Session, "before_commit")
def _withdraw_before_commit(session: Session) -> None:
    session.flush()
    publish: list[str] = []
    for photo in session.info.pop(_TOUCHED, {}).values():
        if should_be_public(photo):
            publish.append(photo.path)
        else:
            move_files(photo.path, to_public=False)
    session.info[_PUBLISH] = publish


@event.listens_for(Session, "after_commit")
def _publish_after_commit(session: Session) -> None:
    for path in session.info.pop(_PUBLISH, []):
        move_files(path, to_public=True)


@event.listens_for(Session, "after_rollback")
def _forget(session: Session) -> None:
    session.info.pop(_TOUCHED, None)
    session.info.pop(_PUBLISH, None)


# --- response models --------------------------------------------------------


def photo_read(photo: Photo) -> PhotoRead:
    return PhotoRead(
        id=photo.id,
        caption=photo.caption,
        url=f"/photos/{photo.path}.webp",
        thumb_url=f"/photos/{photo.path}_480.webp",
        width=photo.width,
        height=photo.height,
        is_cover=photo.is_cover,
        position=photo.position,
    )


def photo_admin_read(photo: Photo) -> PhotoAdminRead:
    """Admin always gets URLs that work, public or not."""
    if should_be_public(photo):
        url, thumb = f"/photos/{photo.path}.webp", f"/photos/{photo.path}_480.webp"
    else:
        url, thumb = f"/api/admin/files/{photo.id}?v=1600", f"/api/admin/files/{photo.id}?v=480"
    return PhotoAdminRead(
        id=photo.id,
        caption=photo.caption,
        url=url,
        thumb_url=thumb,
        width=photo.width,
        height=photo.height,
        is_cover=photo.is_cover,
        position=photo.position,
        owner_kind=photo.owner_kind,
        animal_id=photo.animal_id,
        is_public=photo.is_public,
    )


def og_url(photo: Photo) -> str:
    return f"{config.public_base_url.rstrip('/')}/photos/{photo.path}.jpg"
