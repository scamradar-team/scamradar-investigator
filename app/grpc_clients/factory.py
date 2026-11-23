"""Construye los accesos a servicios según la configuración."""

from dataclasses import dataclass, field

from app.config import Settings
from app.grpc_clients.analysis_cases import AnalysisCasesClient
from app.grpc_clients.analysis_investigations import AnalysisInvestigationGateway
from app.grpc_clients.connection import GrpcConnection
from app.grpc_clients.reports import ReportsGrpcClient
from app.mcp_server.gateways import Gateways


@dataclass
class ServiceConnections:
    """Accesos listos para usar y las conexiones que hay que cerrar al apagar."""

    gateways: Gateways
    connections: list[GrpcConnection] = field(default_factory=list)

    async def close(self) -> None:
        for connection in self.connections:
            await connection.close()


def build_service_connections(settings: Settings) -> ServiceConnections:
    """Usa clientes gRPC reales para los destinos configurados y `Unconfigured*` para el resto."""
    gateways = Gateways()
    result = ServiceConnections(gateways)
    if settings.analysis_grpc_target:
        token = settings.analysis_internal_token.get_secret_value() if settings.analysis_internal_token else None
        analysis = GrpcConnection(settings.analysis_grpc_target, settings.grpc_timeout_seconds, token)
        cases = AnalysisCasesClient(analysis)
        gateways.cases = cases
        gateways.analysis = cases
        gateways.investigations = AnalysisInvestigationGateway(analysis, cases)
        result.connections.append(analysis)
    if settings.reports_grpc_target:
        reports = GrpcConnection(settings.reports_grpc_target, settings.grpc_timeout_seconds)
        gateways.reports = ReportsGrpcClient(reports)
        result.connections.append(reports)
    return result
