import os
import shutil
import tempfile
from pathlib import Path

import psycopg
import pytest

_ADMIN_URL = os.environ.get(
    "TEST_DATABASE_ADMIN_URL", "postgresql://peludinhos:peludinhos@127.0.0.1:5433/peludinhos"
)
_TEST_DB = "peludinhos_test"
_media = Path(tempfile.mkdtemp(prefix="peludinhos-media-"))

os.environ["PELUDINHOS_DATABASE_URL"] = (
    _ADMIN_URL.replace("postgresql://", "postgresql+psycopg://").rsplit("/", 1)[0] + f"/{_TEST_DB}"
)
os.environ["PELUDINHOS_MEDIA_DIR"] = str(_media)
os.environ["PELUDINHOS_INDEX_HTML"] = str(_media / "index.html")
os.environ["PELUDINHOS_PUBLIC_BASE_URL"] = "https://peludinhos.test"
os.environ["PELUDINHOS_SECRET_FILE"] = str(_media / "secret" / "master.key")
os.environ["PELUDINHOS_ERASURE_LIST"] = str(_media / "secret" / "erasures.txt")
(_media / "secret").mkdir()
(_media / "secret" / "master.key").write_text("test-master-secret-" + "x" * 40)

for setting in ("SENTRY_DSN", "WEB_SENTRY_DSN", "CLOUDFLARE_API_TOKEN", "ERASURE_UPLOAD_CMD"):
    os.environ["PELUDINHOS_" + setting] = ""

with psycopg.connect(_ADMIN_URL, autocommit=True) as conn:
    conn.execute(f"DROP DATABASE IF EXISTS {_TEST_DB} WITH (FORCE)")
    conn.execute(f"CREATE DATABASE {_TEST_DB}")

from alembic.config import Config as AlembicConfig  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel, text  # noqa: E402

from alembic import command as alembic_command  # noqa: E402
from app import models  # noqa: E402, F401
from app.auth import login_limiter, set_password  # noqa: E402
from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402

# Build the schema from the migrations, so the tests also check them.
_alembic_cfg = AlembicConfig(str(Path(__file__).parents[1] / "alembic.ini"))
alembic_command.upgrade(_alembic_cfg, "head")

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "senha-forte-123"


@pytest.fixture(autouse=True)
def _clean():
    yield
    tables = ", ".join(t.name for t in SQLModel.metadata.sorted_tables)  # not alembic_version
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    login_limiter.reset()
    (_media / "secret" / "erasures.txt").unlink(missing_ok=True)
    for folder in ("public", "private"):
        shutil.rmtree(_media / folder, ignore_errors=True)
        (_media / folder).mkdir()


@pytest.fixture
def media_dir() -> Path:
    return _media


@pytest.fixture
def session():
    with Session(engine) as s:
        yield s


@pytest.fixture
def admin(session) -> User:
    user = User(email=ADMIN_EMAIL, name="Bia")
    session.add(user)
    session.flush()
    set_password(session, user, ADMIN_PASSWORD)
    session.commit()
    session.refresh(user)
    return user


def make_client() -> TestClient:
    return TestClient(app, base_url="https://testserver", headers={"X-Requested-With": "fetch"})


@pytest.fixture
def client() -> TestClient:
    return make_client()


@pytest.fixture
def admin_client(admin) -> TestClient:
    c = make_client()
    r = c.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return c
