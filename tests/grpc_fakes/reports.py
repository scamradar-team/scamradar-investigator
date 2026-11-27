"""Servidor gRPC de prueba que imita `ListReportHistory` y `GetReportDetail` de scamradar-reports."""

import grpc

from app.grpc_clients.generated import reports_pb2, reports_pb2_grpc


class FakeReports(reports_pb2_grpc.ReportsServicer):
    """Reportes por dominio; como reports, solo devuelve PENDING y VALIDATED."""

    def __init__(self) -> None:
        self.reports: dict[str, list[reports_pb2.ReportDetail]] = {}

    def add(self, domain: str, report_id: str, status: int, description: str = "texto libre", evidence: int = 0) -> None:
        detail = reports_pb2.ReportDetail(report_id=report_id, normalized_domain=domain, title="t", description=description,
                                          created_at="2026-11-20T00:00:00Z", review_status=status,
                                          evidence_references=[f"evidencia-{i}" for i in range(evidence)])
        self.reports.setdefault(domain, []).append(detail)

    def ListReportHistory(self, request, context):
        if "/" in request.domain or "." not in request.domain:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Domain is invalid.")
        items = [r for r in self.reports.get(request.domain, []) if r.review_status in (reports_pb2.PENDING, reports_pb2.VALIDATED)]
        return reports_pb2.ReportHistoryResponse(items=items, total_count=len(items))

    def GetReportDetail(self, request, context):
        # Como reports: id con formato UUID y búsqueda por id y dominio (incluye DISCARDED).
        if len(request.report_id) != 36:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "A valid report ID is required.")
        for detail in self.reports.get(request.domain, []):
            if detail.report_id == request.report_id:
                return detail
        context.abort(grpc.StatusCode.NOT_FOUND, "Report not found.")
