"""Servidores gRPC de prueba (analysis y reports) sobre un puerto local real."""

from concurrent import futures

import grpc

from app.grpc_clients.generated import cases_pb2_grpc, reports_pb2_grpc
from tests.grpc_fakes.cases import ANALYSIS_TOKEN, FakeCases
from tests.grpc_fakes.reports import FakeReports

__all__ = ["ANALYSIS_TOKEN", "FakeCases", "FakeReports", "start_server"]


def start_server(cases: FakeCases, reports: FakeReports) -> tuple[grpc.Server, str]:
    """Levanta ambos servicios en un puerto libre. Devuelve el servidor y su destino host:puerto."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    cases_pb2_grpc.add_CasesServicer_to_server(cases, server)
    reports_pb2_grpc.add_ReportsServicer_to_server(reports, server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    return server, f"127.0.0.1:{port}"
