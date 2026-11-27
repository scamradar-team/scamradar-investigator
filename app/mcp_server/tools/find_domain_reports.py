"""Herramienta MCP `find_domain_reports`: antecedentes de un dominio, distinguiendo estados."""

import re

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel

from app.mcp_server.gateways import DomainReport, GatewayUnavailableError, ReportsGateway
from app.mcp_server.tools.get_case import read_actor

# Hostname ASCII normalizado, igual que el contrato del BFF (sin esquema, puerto, ruta ni IP).
_DOMAIN = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$")
MAX_REPORTS = 50


def normalize_domain(domain: str) -> str | None:
    """Minúsculas y sin punto final; None si no es un hostname válido (sin esquema, ruta, puerto ni IP)."""
    normalized = domain.strip().lower().rstrip(".")
    return normalized if _DOMAIN.fullmatch(normalized) else None


class DomainReportsResult(BaseModel):
    """La ausencia de reportes no significa que el dominio sea seguro."""

    domain: str
    validated_count: int
    pending_count: int
    discarded_count: int
    reports: list[DomainReport]


def register_find_domain_reports(server: MCPServer, gateway: ReportsGateway) -> None:
    """Registra `find_domain_reports` en el servidor MCP."""

    @server.tool(
        name="find_domain_reports",
        description=(
            "Busca reportes sobre un dominio normalizado (por ejemplo tienda.example.test). Solo los "
            "VALIDATED son antecedentes verificados; los PENDING no están revisados. Que no haya "
            "reportes no significa que el dominio sea seguro. No visita el sitio."
        ),
    )
    async def find_domain_reports(domain: str, ctx: Context) -> DomainReportsResult:
        read_actor(ctx)
        normalized = normalize_domain(domain)
        if normalized is None:
            raise ToolError("Dominio inválido: usa solo el hostname, sin esquema ni ruta.")
        try:
            reports = (await gateway.find_domain_reports(normalized))[:MAX_REPORTS]
        except GatewayUnavailableError as exc:
            raise ToolError(str(exc)) from exc
        count = lambda status: sum(1 for r in reports if r.status == status)  # noqa: E731
        return DomainReportsResult(
            domain=normalized,
            validated_count=count("VALIDATED"),
            pending_count=count("PENDING"),
            discarded_count=count("DISCARDED"),
            reports=reports,
        )
