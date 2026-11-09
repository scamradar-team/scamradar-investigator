"""Configuración y protección del endpoint MCP."""

import pytest
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.config import Settings
from app.mcp_server.auth import InternalTokenMiddleware
from tests.conftest import TEST_TOKEN, make_settings


def test_settings_require_a_long_internal_token() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, mcp_internal_token="corto")  # type: ignore[call-arg, arg-type]


def test_settings_hide_secrets_and_use_defaults() -> None:
    settings = make_settings(anthropic_api_key="sk-ant-secreta")
    assert "sk-ant-secreta" not in repr(settings)
    assert TEST_TOKEN not in repr(settings)
    assert settings.agent_max_steps == 8
    assert settings.anthropic_model


def _protected() -> TestClient:
    inner = Starlette(routes=[Route("/", lambda _: PlainTextResponse("dentro"))])
    return TestClient(InternalTokenMiddleware(inner, TEST_TOKEN))


def test_middleware_rejects_missing_or_wrong_token() -> None:
    client = _protected()
    assert client.get("/").status_code == 401
    assert client.get("/", headers={"Authorization": "Bearer otro"}).status_code == 401


def test_middleware_accepts_valid_token() -> None:
    response = _protected().get("/", headers={"Authorization": f"Bearer {TEST_TOKEN}"})
    assert (response.status_code, response.text) == (200, "dentro")


def test_middleware_requires_long_token() -> None:
    with pytest.raises(ValueError):
        InternalTokenMiddleware(Starlette(), "corto")
