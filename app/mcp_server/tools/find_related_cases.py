"""Herramienta MCP `find_related_cases`: otros casos del mismo usuario con coincidencias normalizadas."""

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from app.mcp_server.gateways import CaseGateway, CaseNotFoundError, GatewayUnavailableError, RelatedCaseView
from app.mcp_server.tools.get_case import CASE_ID, read_actor


class RelatedCasesResult(BaseModel):
    """Solo casos del mismo usuario; nunca de otras personas. No haber coincidencias no prueba nada."""

    case_id: str
    related: list[RelatedCaseView] = Field(description="Máximo 10, del más reciente al más antiguo.")


def register_find_related_cases(server: MCPServer, gateway: CaseGateway) -> None:
    """Registra `find_related_cases` en el servidor MCP."""

    @server.tool(
        name="find_related_cases",
        description=(
            "Busca otros casos del mismo usuario con el mismo dominio o vendedor declarado (normalizados). "
            "Solo devuelve identificador, fecha y tipo de coincidencia. Un vendedor declarado igual no prueba "
            "identidad ni culpabilidad."
        ),
    )
    async def find_related_cases(case_id: str, ctx: Context) -> RelatedCasesResult:
        """Devuelve casos propios relacionados con `case_id`."""
        if not CASE_ID.fullmatch(case_id):
            raise ToolError("case_id inválido.")
        identity = read_actor(ctx)
        try:
            related = await gateway.find_related_cases(case_id, identity)
        except CaseNotFoundError as exc:
            raise ToolError("El caso no existe o no está autorizado.") from exc
        except GatewayUnavailableError as exc:
            raise ToolError(str(exc)) from exc
        return RelatedCasesResult(case_id=case_id, related=related)
