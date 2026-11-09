"""Punto de entrada FastAPI: une la entrada REST y el servidor MCP en un solo proceso.

Los módulos siguen separados: `rest/` (entrada), `agent/` (cliente MCP y proveedor) y
`mcp_server/` (herramientas). El agente usa el endpoint MCP por HTTP, como cualquier cliente.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agent.provider import AnthropicProvider, LlmProvider
from app.config import Settings, get_settings
from app.mcp_server.auth import InternalTokenMiddleware
from app.mcp_server.gateways import CaseGateway, UnconfiguredCaseGateway
from app.mcp_server.server import build_mcp_app, build_mcp_server
from app.rest.health import router as health_router


def create_app(
    settings: Settings | None = None,
    case_gateway: CaseGateway | None = None,
    provider: LlmProvider | None = None,
) -> FastAPI:
    """Crea la aplicación. Los parámetros permiten inyectar dobles en pruebas."""
    settings = settings or get_settings()
    mcp_server = build_mcp_server(case_gateway or UnconfiguredCaseGateway())
    mcp_app = build_mcp_app(mcp_server, settings.mcp_allowed_hosts)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with mcp_server.session_manager.run():
            yield

    app = FastAPI(title="ScamRadar Investigator", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.provider = provider or AnthropicProvider(
        settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None,
        settings.anthropic_model,
        settings.provider_timeout_seconds,
    )
    app.include_router(health_router)
    app.mount("/mcp", InternalTokenMiddleware(mcp_app, settings.mcp_internal_token.get_secret_value()))
    return app
