from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import config
from app.monitoring import init_monitoring
from app.photos import ensure_dirs
from app.routers import animals, auth, bazaar, fundraisers, monitoring, preview, reports, settings
from app.routers.admin import adoptions as admin_adoptions
from app.routers.admin import animals as admin_animals
from app.routers.admin import audit as admin_audit
from app.routers.admin import bazaar as admin_bazaar
from app.routers.admin import expenses as admin_expenses
from app.routers.admin import files as admin_files
from app.routers.admin import foster_stays as admin_foster_stays
from app.routers.admin import fundraisers as admin_fundraisers
from app.routers.admin import people as admin_people
from app.routers.admin import photos as admin_photos
from app.routers.admin import settings as admin_settings
from app.routers.admin import timeline as admin_timeline
from app.routers.admin import trash as admin_trash
from app.routers.admin import users as admin_users

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

init_monitoring()

# The interactive docs list every admin route; production turns them off.
app = FastAPI(
    title="Peludinhos API",
    docs_url="/api/docs" if config.api_docs else None,
    openapi_url="/api/openapi.json" if config.api_docs else None,
    redoc_url=None,
)


@app.middleware("http")
async def csrf_and_cache_headers(request: Request, call_next):
    """CSRF (spec §3): SameSite=Lax plus a required custom header on every
    request that changes data. Browsers can't send it cross-site without CORS,
    and the API allows no CORS. `/api` responses are never cached (spec §9)."""
    is_api = request.url.path.startswith("/api/")
    if is_api and request.method not in SAFE_METHODS and "x-requested-with" not in request.headers:
        return JSONResponse(
            {"detail": "Cabeçalho X-Requested-With ausente."},
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )
    response = await call_next(request)
    if is_api:
        response.headers["Cache-Control"] = "no-store"
    return response


ensure_dirs()

for module in (
    auth,
    animals,
    fundraisers,
    bazaar,
    reports,
    settings,
    monitoring,
    admin_animals,
    admin_timeline,
    admin_fundraisers,
    admin_expenses,
    admin_photos,
    admin_files,
    admin_settings,
    admin_trash,
    admin_people,
    admin_adoptions,
    admin_foster_stays,
    admin_bazaar,
    admin_users,
    admin_audit,
    preview,
):
    app.include_router(module.router)
