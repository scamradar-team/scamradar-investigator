"""Cliente gRPC de antecedentes en scamradar-reports (servicio `reports.Reports`)."""

import grpc

from app.grpc_clients.connection import GrpcConnection, describe, status_of
from app.grpc_clients.generated import reports_pb2, reports_pb2_grpc
from app.grpc_clients.mapping import to_domain_reports
from app.mcp_server.gateways import DomainReport, GatewayUnavailableError

SERVICE = "scamradar-reports"
PAGE_SIZE = 50


class ReportsGrpcClient:
    """Implementa `ReportsGateway` con `ListReportHistory` (primera página, máximo 50 reportes).

    reports solo devuelve reportes PENDING y VALIDATED; los descartados no son antecedentes.
    """

    def __init__(self, connection: GrpcConnection) -> None:
        self._connection = connection

    async def find_domain_reports(self, domain: str) -> list[DomainReport]:
        stub = reports_pb2_grpc.ReportsStub(self._connection.channel)
        try:
            response = await stub.ListReportHistory(
                reports_pb2.ReportHistoryRequest(domain=domain, page_size=PAGE_SIZE, page_token=0),
                metadata=self._connection.metadata(),
                timeout=self._connection.timeout,
            )
        except grpc.aio.AioRpcError as error:
            if status_of(error) == grpc.StatusCode.INVALID_ARGUMENT:
                raise GatewayUnavailableError(f"{SERVICE} rechazó el dominio consultado.") from error
            raise GatewayUnavailableError(describe(SERVICE, error)) from error
        return to_domain_reports(list(response.items))
