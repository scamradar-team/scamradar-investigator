"""Punto de entrada FastAPI: une la entrada REST y el servidor MCP en un solo proceso.

Los módulos siguen separados: `rest/` (entrada), `investigations/` (trabajos), `agent/` (cliente MCP,
proveedor y bucle) y `mcp_server/` (herramientas). El agente usa el endpoint MCP por HTTP.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agent.loop import AgentLimits
from app.agent.mcp_client import McpToolClient
from app.agent.provider import AnthropicProvider
from app.agent.provider_types import LlmProvider
from app.config import Settings, get_settings
from app.identity import IdentityContext
from app.grpc_clients.factory import ServiceConnections, build_service_connections
from app.investigations.runner import InvestigationRunner
from app.investigations.service import InvestigationService
from app.mcp_server.auth import InternalTokenMiddleware
from app.mcp_server.gateways import Gateways
from app.mcp_server.server import build_mcp_app, build_mcp_server
from app.rest.errors import register_error_handlers
from app.rest.health import router as health_router
from app.rest.investigations import router as investigations_router


def _build_runner(settings: Settings, gateways: Gateways, provider: LlmProvider) -> InvestigationRunner:
    token = settings.mcp_internal_token.get_secret_value()

    def open_session(identity: IdentityContext) -> McpToolClient:
        return McpToolClient(settings.mcp_server_url, token, identity, settings.mcp_timeout_seconds)

    limits = AgentLimits(settings.agent_max_steps, settings.agent_max_input_chars, settings.agent_max_output_tokens)
    return InvestigationRunner(
        gateways.investigations, provider, open_session, limits,
        settings.agent_timeout_seconds, settings.max_concurrent_investigations,
    )


def create_app(
    settings: Settings | None = None,
    gateways: Gateways | None = None,
    provider: LlmProvider | None = None,
) -> FastAPI:
    """Crea la aplicación. Los parámetros permiten inyectar dobles en pruebas.

    Sin `gateways`, usa clientes gRPC reales hacia los destinos configurados en `settings`.
    """
    settings = settings or get_settings()
    services = ServiceConnections(gateways) if gateways else build_service_connections(settings)
    gateways = services.gateways
    mcp_server = build_mcp_server(gateways)
    mcp_app = build_mcp_app(mcp_server, settings.mcp_allowed_hosts)
    provider = provider or AnthropicProvider(
        settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None,
        settings.anthropic_model,
        settings.provider_timeout_seconds,
    )
    runner = _build_runner(settings, gateways, provider)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with mcp_server.session_manager.run():
            yield
            await runner.wait_idle()
        await services.close()

    app = FastAPI(title="ScamRadar Investigator", version="0.2.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.provider = provider
    app.state.runner = runner
    app.state.investigations = InvestigationService(gateways.investigations, runner)
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(investigations_router)
    app.mount("/mcp", InternalTokenMiddleware(mcp_app, settings.mcp_internal_token.get_secret_value()))
    return app
