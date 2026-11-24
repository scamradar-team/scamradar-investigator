"""Herramienta MCP `save_investigation_report`: guarda un informe validado a través de analysis.

No se ofrece al modelo: la invoca el ejecutor de la investigación, después de validar el informe.
"""

import re

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel

from app.investigations.gateway import (
    InvestigationConflictError,
    InvestigationGateway,
    InvestigationNotFoundError,
    PersistenceUnavailableError,
)
from app.investigations.models import InvestigationReport
from app.mcp_server.tools.get_case import read_actor

TOOL_NAME = "save_investigation_report"
_INVESTIGATION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class SaveReportResult(BaseModel):
    investigation_id: str
    saved: bool


def register_save_investigation_report(server: MCPServer, gateway: InvestigationGateway) -> None:
    """Registra `save_investigation_report` en el servidor MCP."""

    @server.tool(
        name=TOOL_NAME,
        description="Guarda el informe validado de una investigación del usuario y la marca como completada.",
    )
    async def save_investigation_report(investigation_id: str, report: InvestigationReport, ctx: Context) -> SaveReportResult:
        if not _INVESTIGATION_ID.fullmatch(investigation_id):
            raise ToolError("investigation_id inválido.")
        identity = read_actor(ctx)
        try:
            await gateway.complete(investigation_id, identity, report)
        except InvestigationNotFoundError as exc:
            raise ToolError("La investigación no existe o no está autorizada.") from exc
        except InvestigationConflictError as exc:
            raise ToolError("La investigación no admite guardar un informe en su estado actual.") from exc
        except PersistenceUnavailableError as exc:
            raise ToolError(str(exc)) from exc
        return SaveReportResult(investigation_id=investigation_id, saved=True)
