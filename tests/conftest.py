"""Fixtures comunes: configuración de prueba, dobles, servidor uvicorn real y servidores gRPC de prueba."""

import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
import uvicorn

if TYPE_CHECKING:
    from tests.grpc_fakes import FakeCases, FakeReports

from app.config import Settings
from app.main import create_app
from tests.doubles import OWNER, InMemoryBackend
from tests.fake_provider import PolicyProvider

TEST_TOKEN = "token-de-prueba-suficientemente-largo"
BFF_TOKEN = "token-bff-de-prueba-suficientemente-largo"
BFF_AUTH = {"Authorization": f"Bearer {BFF_TOKEN}"}

__all__ = ["BFF_AUTH", "BFF_TOKEN", "OWNER", "TEST_TOKEN", "GrpcBackends", "LiveServer", "make_settings"]


@dataclass
class LiveServer:
    """Aplicación levantada con uvicorn real junto con sus dobles, para inspeccionarlos."""

    url: str
    backend: InMemoryBackend
    provider: PolicyProvider


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def make_settings(port: int = 8000, **overrides: object) -> Settings:
    values = {
        "mcp_internal_token": TEST_TOKEN,
        "bff_internal_token": BFF_TOKEN,
        "mcp_server_url": f"http://127.0.0.1:{port}/mcp/",
        "anthropic_api_key": None,
        "gemini_api_key": None,
        **overrides,
    }
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.fixture(scope="session")
def live_server() -> Iterator[LiveServer]:
    """Levanta la aplicación con uvicorn en un puerto libre (REST y MCP por HTTP real)."""
    port = free_port()
    backend, provider = InMemoryBackend(), PolicyProvider()
    app = create_app(make_settings(port), gateways=backend.gateways(), provider=provider)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("uvicorn no arrancó a tiempo")
        time.sleep(0.05)
    yield LiveServer(f"http://127.0.0.1:{port}", backend, provider)
    server.should_exit = True
    thread.join(timeout=5)


@dataclass
class GrpcBackends:
    """Servidores gRPC de prueba de analysis y reports, y su destino host:puerto."""

    cases: "FakeCases"
    reports: "FakeReports"
    target: str


@pytest.fixture(scope="session")
def grpc_backends() -> Iterator[GrpcBackends]:
    """Levanta analysis y reports de prueba sobre gRPC real en un puerto libre."""
    from tests.grpc_fakes import FakeCases, FakeReports, start_server

    cases, reports = FakeCases(), FakeReports()
    server, target = start_server(cases, reports)
    yield GrpcBackends(cases, reports, target)
    server.stop(grace=None)
