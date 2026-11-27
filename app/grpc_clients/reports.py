"""Cliente gRPC de antecedentes en scamradar-reports (servicio `reports.Reports`)."""

import grpc

from app.grpc_clients.connection import GrpcConnection, describe, status_of
from app.grpc_clients.generated import reports_pb2, reports_pb2_grpc
from app.grpc_clients.mapping import UnexpectedResponseError, to_domain_reports, to_report_detail
from app.mcp_server.gateways import DomainReport, GatewayUnavailableError, ReportDetailView, ReportNotFoundError

SERVICE = "scamradar-reports"
PAGE_SIZE = 50


class ReportsGrpcClient:
    """Implementa `ReportsGateway` con `ListReportHistory` (primera página, máximo 50) y `GetReportDetail`.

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

    async def get_report_details(self, report_id: str, domain: str) -> ReportDetailView:
        """`GetReportDetail` exige el id y el dominio del reporte; un id inválido se trata como inexistente."""
        stub = reports_pb2_grpc.ReportsStub(self._connection.channel)
        try:
            response = await stub.GetReportDetail(
                reports_pb2.ReportDetailRequest(report_id=report_id, domain=domain),
                metadata=self._connection.metadata(),
                timeout=self._connection.timeout,
            )
        except grpc.aio.AioRpcError as error:
            if status_of(error) in {grpc.StatusCode.NOT_FOUND, grpc.StatusCode.INVALID_ARGUMENT}:
                raise ReportNotFoundError(report_id) from error
            raise GatewayUnavailableError(describe(SERVICE, error)) from error
        try:
            detail = to_report_detail(response)
        except UnexpectedResponseError as exc:
            raise GatewayUnavailableError(f"{SERVICE} devolvió un reporte con formato inesperado.") from exc
        if detail.report_id != report_id or detail.domain != domain:
            raise GatewayUnavailableError(f"{SERVICE} devolvió un reporte distinto al solicitado.")
        return detail
