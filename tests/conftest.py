"""Fixtures comunes: configuración de prueba, gateway doble y servidor uvicorn real."""

import socket
import threading
import time
from collections.abc import Iterator

import pytest
import uvicorn

from app.agent.provider import ProviderStatus
from app.config import Settings
from app.main import create_app
from app.mcp_server.gateways import CaseNotFoundError, CaseView

TEST_TOKEN = "token-de-prueba-suficientemente-largo"
OWNER = "user_01"


class InMemoryCaseGateway:
    """Doble de prueba de analysis. Solo demuestra el recorrido MCP, no la integración gRPC."""

    def __init__(self) -> None:
        self.cases = {
            "case_01": (OWNER, CaseView(case_id="case_01", offer_text="Gana dinero rápido", created_at="2026-11-07T00:00:00Z"))
        }

    async def get_case(self, case_id: str, owner_user_id: str) -> CaseView:
        owner, case = self.cases.get(case_id, (None, None))
        if case is None or owner != owner_user_id:
            raise CaseNotFoundError(case_id)
        return case


class FakeProvider:
    """Proveedor simulado: no contacta a Anthropic."""

    def __init__(self, state: str = "ready") -> None:
        self.model = "modelo-de-prueba"
        self.state = state

    async def check(self) -> ProviderStatus:
        return ProviderStatus(self.state, self.model, "simulado")  # type: ignore[arg-type]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def make_settings(port: int = 8000, **overrides: object) -> Settings:
    values = {
        "mcp_internal_token": TEST_TOKEN,
        "mcp_server_url": f"http://127.0.0.1:{port}/mcp/",
        "anthropic_api_key": None,
        **overrides,
    }
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.fixture(scope="session")
def live_server() -> Iterator[str]:
    """Levanta la aplicación con uvicorn en un puerto libre y devuelve su URL base."""
    port = free_port()
    app = create_app(make_settings(port), case_gateway=InMemoryCaseGateway(), provider=FakeProvider())
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("uvicorn no arrancó a tiempo")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)
