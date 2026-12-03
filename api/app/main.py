from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.photos import ensure_dirs
from app.routers import admin, auth, preview, public

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

app = FastAPI(title="Peludinhos API", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)


@app.middleware("http")
async def csrf_and_cache_headers(request: Request, call_next):
    """CSRF (spec §3): SameSite=Lax plus a required custom header on every
    request that changes data. Browsers can't send it cross-site without CORS,
    and the API allows no CORS. `/api` responses are never cached (spec §9)."""
    is_api = request.url.path.startswith("/api/")
    if is_api and request.method not in SAFE_METHODS and "x-requested-with" not in request.headers:
        return JSONResponse({"detail": "Cabeçalho X-Requested-With ausente."}, status_code=403)
    response = await call_next(request)
    if is_api:
        response.headers["Cache-Control"] = "no-store"
    return response


ensure_dirs()

app.include_router(auth.router)
app.include_router(public.router)
app.include_router(admin.router)
app.include_router(preview.router)
