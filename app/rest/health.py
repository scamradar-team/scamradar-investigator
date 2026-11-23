"""Endpoints REST de salud del investigador."""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.agent.mcp_client import McpToolClient
from app.identity import IdentityContext

router = APIRouter(tags=["salud"])

# Identidad técnica: solo se usa para listar herramientas; no consulta datos de ningún usuario.
HEALTH_IDENTITY = IdentityContext(
    subject_id="00000000-0000-0000-0000-000000000000",
    role="USER",
    correlation_id="00000000-0000-0000-0000-000000000000",
    auth_version=1,
)


class DependencyStatus(BaseModel):
    """Estado de las dependencias que necesita una investigación."""

    status: Literal["ok", "degraded"]
    mcp_tools: list[str]
    mcp_error: str | None
    provider_state: str
    provider_model: str
    provider_detail: str


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness: el proceso responde."""
    return {"status": "ok"}


@router.get("/health/dependencies", response_model=DependencyStatus)
async def dependencies(request: Request) -> DependencyStatus:
    """Descubre las herramientas del servidor MCP con el cliente MCP real y verifica el proveedor.

    No ejecuta herramientas ni genera texto con el modelo.
    """
    settings = request.app.state.settings
    tools: list[str] = []
    mcp_error: str | None = None
    try:
        async with McpToolClient(
            settings.mcp_server_url,
            settings.mcp_internal_token.get_secret_value(),
            identity=HEALTH_IDENTITY,
            timeout_seconds=settings.mcp_timeout_seconds,
        ) as client:
            tools = await client.list_tool_names()
    except Exception:  # noqa: BLE001 - se informa sin detalles internos
        mcp_error = "No se pudo conectar con el servidor MCP."

    provider = await request.app.state.provider.check()
    ok = mcp_error is None and provider.ready
    return DependencyStatus(
        status="ok" if ok else "degraded",
        mcp_tools=tools,
        mcp_error=mcp_error,
        provider_state=provider.state,
        provider_model=provider.model,
        provider_detail=provider.detail,
    )
