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
    # /api/docs and /api/openapi.json; off in production (compose.yaml).
    api_docs: bool = True
    # Master secret for CPF encryption and its blind index (spec §7). Lives on
    # a backup=0 mount, outside the database and the container's backups.
    secret_file: Path = Path("var/secret/master.key")
    # Ids of erased people, kept next to the secret (spec §7).
    erasure_list: Path = Path("var/secret/erasures.txt")
    # Copies the erasure list off-site after each erasure, e.g.
    # "restic backup --tag erasures". The list's path is appended. Empty: skipped
    # (development only; production must set it).
    erasure_upload_cmd: str = ""
    cloudflare_zone_id: str = ""
    cloudflare_api_token: str = ""
    # GlitchTip (Sentry-compatible) error reporting. Empty: off.
    sentry_dsn: str = ""
    # The web app's project; its reports reach GlitchTip through the API
    # (/api/monitoring/envelope), so the browser never needs the DSN.
    web_sentry_dsn: str = ""
    sentry_environment: str = "production"
    # The deployed commit, baked into the images (Dockerfile build arg).
    release: str = "dev"
    max_upload_bytes: int = 20 * 1024 * 1024
    login_attempts_per_minute: int = 5


config = Config()
