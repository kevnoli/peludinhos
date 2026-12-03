from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    """Runtime configuration, read from `PELUDINHOS_*` env vars (or `.env`)."""

    model_config = SettingsConfigDict(env_prefix="PELUDINHOS_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://peludinhos:peludinhos@127.0.0.1:5433/peludinhos"
    sql_echo: bool = False
    # Photos live under media_dir/public (served by nginx as /photos) or
    # media_dir/private (never served; only through /api/admin/files).
    media_dir: Path = Path("var/media")
    # Absolute origin used in og:image and other links that leave the site.
    public_base_url: str = "http://localhost:5173"
    # The built frontend's index.html, used by the link-preview route.
    index_html: Path = Path("var/index.html")
    # Off only for plain-HTTP local development; the cookie is then `session`
    # instead of `__Host-session`.
    cookie_secure: bool = True
    max_upload_bytes: int = 20 * 1024 * 1024
    login_attempts_per_minute: int = 5


config = Config()
