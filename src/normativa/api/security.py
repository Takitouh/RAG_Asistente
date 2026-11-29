"""Controles de la frontera HTTP administrativa."""
from __future__ import annotations

import hmac
import re
import secrets
import time
from threading import Lock
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Cookie, Header, HTTPException, Request

from normativa.config import settings

COOKIE = "admin_session"
DEV_ORIGINS = tuple(
    f"http://{host}:{port}"
    for host in ("localhost", "127.0.0.1") for port in (5173, 3000, 4173)
)
_sessions: dict[str, float] = {}
_lock = Lock()
_login_window = 0.0
_login_attempts = 0


def validate_production() -> None:
    key = settings.ADMIN_API_KEY
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", key)
        or not re.search(r"[A-Z]", key) or not re.search(r"[a-z]", key)
        or not re.search(r"\d", key) or len(set(key)) < 14
        or re.search(r"password|placeholder|cambiar|changeme|example|admin.secret", key, re.I)
    ):
        raise RuntimeError("Producción requiere ADMIN_API_KEY aleatoria de al menos 32 caracteres.")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?", settings.PUBLIC_ORIGIN):
        raise RuntimeError("Producción requiere PUBLIC_ORIGIN como un origen HTTPS exacto.")
    origin = urlsplit(settings.PUBLIC_ORIGIN)
    if not origin.hostname or origin.hostname in {"localhost", "127.0.0.1"}:
        raise RuntimeError("Configure el nombre HTTPS público de producción.")


def verify_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    source = request.headers.get("sec-fetch-site")
    if settings.APP_ENV == "production":
        allowed = {settings.PUBLIC_ORIGIN}
    else:
        allowed = {str(request.base_url).rstrip("/"), *DEV_ORIGINS}
    if source == "cross-site" or (origin is not None and origin not in allowed):
        raise HTTPException(403, "Origen no autorizado.")
    if source is not None and source != "none" and origin is None:
        raise HTTPException(403, "Origen requerido.")


def key_matches(key: str) -> bool:
    expected = settings.ADMIN_API_KEY
    return bool(expected) and hmac.compare_digest(key.encode(), expected.encode())


def limit_login() -> None:
    global _login_window, _login_attempts
    now = time.monotonic()
    with _lock:
        if now >= _login_window:
            _login_window = now + 60
            _login_attempts = 0
        if _login_attempts >= 20:
            raise HTTPException(429, "Intente ingresar en un minuto.", headers={"Retry-After": "60"})
        _login_attempts += 1


def create_session(previous: str | None) -> str:
    token = secrets.token_urlsafe(32)
    now = time.monotonic()
    with _lock:
        for old, expiry in list(_sessions.items()):
            if expiry <= now or old == previous:
                _sessions.pop(old)
        if len(_sessions) >= 128:
            _sessions.pop(next(iter(_sessions)))
        _sessions[token] = now + settings.ADMIN_SESSION_SECONDS
    return token


def revoke_session(token: str | None) -> None:
    if token:
        with _lock:
            _sessions.pop(token, None)


def verify_admin_key(
    request: Request,
    x_admin_key: Annotated[str | None, Header(alias="X-Admin-Key")] = None,
    authorization: Annotated[str | None, Header()] = None,
    admin_session: Annotated[str | None, Cookie()] = None,
) -> bool:
    bearer = authorization.removeprefix("Bearer ").strip() if authorization and authorization.startswith("Bearer ") else ""
    if key_matches(x_admin_key or bearer):
        return True
    if admin_session:
        with _lock:
            valid = _sessions.get(admin_session, 0) > time.monotonic()
        if valid:
            if request.method not in {"GET", "HEAD", "OPTIONS"}:
                verify_origin(request)
            return True
    raise HTTPException(401, "Se requiere una sesión administrativa válida.")
