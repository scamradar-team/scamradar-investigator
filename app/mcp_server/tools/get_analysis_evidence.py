"""Herramienta MCP `get_analysis_evidence`: reglas activadas y evidencias del análisis de un caso."""

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel

from app.mcp_server.gateways import AnalysisGateway, AnalysisView, CaseNotFoundError, GatewayUnavailableError
from app.mcp_server.tools.get_case import CASE_ID, read_actor


class AnalysisEvidenceResult(BaseModel):
    """`available` es False cuando el caso existe pero aún no tiene análisis."""

    available: bool
    analysis: AnalysisView | None = None


def register_get_analysis_evidence(server: MCPServer, gateway: AnalysisGateway) -> None:
    """Registra `get_analysis_evidence` en el servidor MCP."""

    @server.tool(
        name="get_analysis_evidence",
        description=(
            "Devuelve la puntuación orientativa, la versión de reglas y las evidencias (con evidence_id) "
            "del análisis por reglas de un caso del usuario. Las señales no prueban fraude por sí solas."
        ),
    )
    async def get_analysis_evidence(case_id: str, ctx: Context) -> AnalysisEvidenceResult:
        if not CASE_ID.fullmatch(case_id):
            raise ToolError("case_id inválido.")
        identity = read_actor(ctx)
        try:
            analysis = await gateway.get_analysis(case_id, identity)
        except CaseNotFoundError as exc:
            raise ToolError("El caso no existe o no está autorizado.") from exc
        except GatewayUnavailableError as exc:
            raise ToolError(str(exc)) from exc
        return AnalysisEvidenceResult(available=analysis is not None, analysis=analysis)
