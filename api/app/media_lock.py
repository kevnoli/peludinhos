"""Coordinate file changes and snapshots on the shared Linux media mount."""

from collections.abc import Generator
from contextlib import contextmanager
from fcntl import LOCK_EX, flock

from app.config import config


@contextmanager
def media_lock(name: str = "files") -> Generator[None]:
    config.media_dir.mkdir(parents=True, exist_ok=True)
    with (config.media_dir / f".{name}.lock").open("ab") as lock:
        flock(lock, LOCK_EX)
        yield
