import sys
import types
from unittest.mock import MagicMock

import pytest

from app import create_app


def test_missing_openai_key_fails_fast(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("TESTING", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        create_app({
            "TESTING": False,
            "JWT_SECRET_KEY": "present",
        })


def test_missing_jwt_secret_fails_fast(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-used")
    monkeypatch.delenv("TESTING", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        create_app({
            "TESTING": False,
            "JWT_SECRET_KEY": "",
        })


def test_testing_mode_allows_missing_secrets(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("TESTING", "1")
    auth_mod = types.ModuleType("app.auth.routes")
    auth_mod.auth = MagicMock()
    main_mod = types.ModuleType("app.main.routes")
    main_mod.main = MagicMock()
    monkeypatch.setitem(sys.modules, "app.auth.routes", auth_mod)
    monkeypatch.setitem(sys.modules, "app.main.routes", main_mod)
    app = create_app({
        "TESTING": True,
        "JWT_SECRET_KEY": "test-jwt-secret-key-32bytes-min",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "RATELIMIT_STORAGE_URI": "memory://",
    })
    assert app.config["TESTING"] is True
