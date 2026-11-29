"""Construcción del servidor MCP de ScamRadar (Streamable HTTP)."""

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from app.mcp_server.gateways import Gateways
from app.mcp_server.tools.find_domain_reports import register_find_domain_reports
from app.mcp_server.tools.find_related_cases import register_find_related_cases
from app.mcp_server.tools.get_analysis_evidence import register_get_analysis_evidence
from app.mcp_server.tools.get_case import register_get_case
from app.mcp_server.tools.get_report_details import register_get_report_details
from app.mcp_server.tools.save_investigation_report import register_save_investigation_report

SERVER_NAME = "scamradar-investigator"


def build_mcp_server(gateways: Gateways) -> MCPServer:
    """Crea el servidor MCP y registra sus herramientas.

    Args:
        gateways: accesos a analysis y reports usados por las herramientas.
    """
    server = MCPServer(
        name=SERVER_NAME,
        instructions="Herramientas para investigar ofertas registradas en ScamRadar. No visitan sitios externos.",
    )
    register_get_case(server, gateways.cases)
    register_get_analysis_evidence(server, gateways.analysis)
    register_find_domain_reports(server, gateways.reports)
    register_get_report_details(server, gateways.reports)
    register_find_related_cases(server, gateways.cases)
    register_save_investigation_report(server, gateways.investigations)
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
