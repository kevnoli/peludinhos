"""Private files such as signed adoption terms (spec §9): validated by
content, always in the private folder, never served by nginx."""

import io
import uuid
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from app.media_lock import media_lock
from app.photos import ACCEPTED_FORMATS, BadImage, private_dir

MAX_TERM_EDGE = 2400


def store_term(data: bytes) -> tuple[str, str]:
    """Write a PDF as is, or an image re-encoded as JPEG without metadata.
    Returns (file name, content type)."""
    private_dir().mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex
    if data.startswith(b"%PDF-"):
        name = f"{stem}.pdf"
        with media_lock():
            (private_dir() / name).write_bytes(data)
        return name, "application/pdf"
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
        raise BadImage("Envie um PDF ou uma foto (JPEG, PNG, WebP ou HEIC).") from e
    if fmt not in ACCEPTED_FORMATS:
        raise BadImage("Envie um PDF ou uma foto (JPEG, PNG, WebP ou HEIC).")
    image = ImageOps.exif_transpose(image).convert("RGB")
    clean = Image.new("RGB", image.size)
    clean.paste(image)
    clean.thumbnail((MAX_TERM_EDGE, MAX_TERM_EDGE), Image.Resampling.LANCZOS)
    name = f"{stem}.jpg"
    with media_lock():
        clean.save(private_dir() / name, "JPEG", quality=88)
    return name, "image/jpeg"


def delete_file(name: str) -> None:
    with media_lock():
        (private_dir() / name).unlink(missing_ok=True)
