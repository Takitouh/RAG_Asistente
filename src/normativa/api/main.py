import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from normativa.api.admin import admin_router, public_versions_router
from normativa.api.documents import documents_router
from normativa.api.query import query_router
from normativa.api.security import DEV_ORIGINS, validate_production
from normativa.config import settings
from normativa.corpus.db import init_db


def _resolve_frontend_dir() -> Path:
    if frontend := os.getenv("FRONTEND_DIR"):
        return Path(frontend)
    production = Path("/app/frontend/dist")
    if production.is_dir():
        return production
    return Path(__file__).resolve().parents[3] / "frontend" / "dist"


_FRONTEND_DIR = _resolve_frontend_dir()
_PRODUCTION = settings.APP_ENV == "production"


@asynccontextmanager
async def lifespan(app: FastAPI):
    if _PRODUCTION:
        validate_production()
        if not (_FRONTEND_DIR / "index.html").is_file() or not (_FRONTEND_DIR / "assets").is_dir():
            raise RuntimeError("Producción requiere el frontend compilado con npm run build.")
    init_db()
    yield


class RequestBodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return
        path = scope["path"].rstrip("/")
        limit = settings.MAX_PDF_BYTES + 65536 if path == "/api/admin/documents" else 16384
        try:
            length = int(Headers(scope=scope).get("content-length", "0"))
        except ValueError:
            length = -1
        if not 0 <= length <= limit:
            await JSONResponse({"detail": "Tamaño de solicitud no permitido."}, status_code=413)(scope, receive, send)
            return
        count = 0

        async def limited_receive() -> Message:
            nonlocal count
            message = await receive()
            count += len(message.get("body", b""))
            if count > limit:
                raise HTTPException(413, "Tamaño de solicitud no permitido.")
            return message

        await self.app(scope, limited_receive, send)


app = FastAPI(
    title="Normativa TG", lifespan=lifespan, redirect_slashes=False,
    docs_url=None if _PRODUCTION else "/docs",
    redoc_url=None if _PRODUCTION else "/redoc",
    openapi_url=None if _PRODUCTION else "/openapi.json",
)
app.add_middleware(RequestBodyLimit)
if not _PRODUCTION:
    app.add_middleware(
        CORSMiddleware, allow_origins=list(DEV_ORIGINS), allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Admin-Key", "Authorization"],
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    if request.url.path.startswith("/api/admin"):
        response.headers["Cache-Control"] = "no-store"
    if _PRODUCTION:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "object-src 'none'; frame-src 'self'; frame-ancestors 'self'; form-action 'self'"
        )
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "Revise los campos de la solicitud."}, status_code=422)


app.include_router(public_versions_router)
app.include_router(documents_router)
app.include_router(admin_router)
app.include_router(query_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
@app.get("/admin", include_in_schema=False)
@app.get("/admin/login", include_in_schema=False)
def serve_spa() -> FileResponse:
    index = _FRONTEND_DIR / "index.html"
    if not index.is_file():
        raise HTTPException(404)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})


@app.get("/assets/{name}", include_in_schema=False)
def serve_asset(name: str) -> FileResponse:
    if not re.fullmatch(r"[\w-]+-[\w-]+\.(?:js|css|png|svg|webp|woff2)", name):
        raise HTTPException(404)
    directory = (_FRONTEND_DIR / "assets").resolve()
    asset = directory / name
    if not asset.is_file() or asset.is_symlink():
        raise HTTPException(404)
    return FileResponse(asset, headers={"Cache-Control": "public, max-age=31536000, immutable"})
