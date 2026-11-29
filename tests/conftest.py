import secrets

import pytest

from normativa.api import security
from normativa.config import settings


@pytest.fixture(autouse=True)
def isolated_admin_settings(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_API_KEY", secrets.token_urlsafe(32))
    monkeypatch.setattr(security, "_sessions", {})
    monkeypatch.setattr(security, "_login_window", 0.0)
    monkeypatch.setattr(security, "_login_attempts", 0)
