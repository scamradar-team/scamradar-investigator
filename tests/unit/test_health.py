"""Endpoints de salud con dependencias degradadas."""

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings
from tests.doubles import InMemoryBackend
from tests.fake_provider import ScriptedProvider


def test_health_is_ok() -> None:
    app = create_app(make_settings(), gateways=InMemoryBackend().gateways(), provider=ScriptedProvider([]))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_dependencies_degraded_when_mcp_unreachable_and_provider_missing() -> None:
    settings = make_settings(port=1)
    app = create_app(settings, gateways=InMemoryBackend().gateways(), provider=ScriptedProvider([], "not_configured"))
    with TestClient(app) as client:
        body = client.get("/health/dependencies").json()
    assert body["status"] == "degraded"
    assert body["mcp_error"] == "No se pudo conectar con el servidor MCP."
    assert body["provider_state"] == "not_configured"
    assert body["mcp_tools"] == []


def test_docs_are_disabled() -> None:
    app = create_app(make_settings(), gateways=InMemoryBackend().gateways(), provider=ScriptedProvider([]))
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
