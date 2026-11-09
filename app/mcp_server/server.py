"""Construcción del servidor MCP de ScamRadar (Streamable HTTP)."""

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from app.mcp_server.gateways import CaseGateway
from app.mcp_server.tools.get_case import register_get_case

SERVER_NAME = "scamradar-investigator"


def build_mcp_server(case_gateway: CaseGateway) -> MCPServer:
    """Crea el servidor MCP y registra sus herramientas.

    Args:
        case_gateway: acceso a casos en scamradar-analysis.
    """
    server = MCPServer(
        name=SERVER_NAME,
        instructions="Herramientas de solo lectura para investigar ofertas registradas en ScamRadar.",
    )
    register_get_case(server, case_gateway)
    return server


def build_mcp_app(server: MCPServer, allowed_hosts: list[str]) -> Starlette:
    """Devuelve la aplicación ASGI Streamable HTTP del servidor, montable en FastAPI.

    Usa modo sin estado y respuestas JSON: cada investigación abre su propia sesión corta.
    `allowed_hosts` protege contra DNS rebinding (por ejemplo, "investigator:*" en Docker).
    """
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=[],
    )
    return server.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=security,
    )
