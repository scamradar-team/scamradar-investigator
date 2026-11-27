"""get_report_details: cliente gRPC contra un servidor de prueba y esquema de la herramienta MCP."""

import pytest
from mcp import Client

from app.grpc_clients.connection import GrpcConnection
from app.grpc_clients.generated import reports_pb2
from app.grpc_clients.mapping import MAX_REPORT_TEXT
from app.grpc_clients.reports import ReportsGrpcClient
from app.mcp_server.gateways import GatewayUnavailableError, Gateways, ReportNotFoundError
from app.mcp_server.server import build_mcp_server
from tests.conftest import GrpcBackends
from tests.doubles import InMemoryBackend

pytestmark = pytest.mark.anyio

REPORT_ID = "6b1f9a52-3c4d-4e5f-8a9b-0c1d2e3f4a5b"


def client(backends: GrpcBackends) -> ReportsGrpcClient:
    return ReportsGrpcClient(GrpcConnection(backends.target, 2.0))


async def test_detail_is_minimal_and_trims_free_text(grpc_backends: GrpcBackends) -> None:
    grpc_backends.reports.add("antecedentes.cl", REPORT_ID, reports_pb2.PENDING, "x" * 5000, evidence=2)
    detail = await client(grpc_backends).get_report_details(REPORT_ID, "antecedentes.cl")
    assert (detail.status, detail.verified, detail.evidence_count) == ("PENDING", False, 2)
    assert len(detail.description) == MAX_REPORT_TEXT
    assert "evidence_references" not in detail.model_dump()


async def test_validated_and_discarded_keep_their_status(grpc_backends: GrpcBackends) -> None:
    other = "7c2a0b63-4d5e-4f60-9b0c-1d2e3f4a5b6c"
    grpc_backends.reports.add("validados.cl", REPORT_ID, reports_pb2.VALIDATED)
    grpc_backends.reports.add("validados.cl", other, reports_pb2.DISCARDED)
    assert (await client(grpc_backends).get_report_details(REPORT_ID, "validados.cl")).verified is True
    discarded = await client(grpc_backends).get_report_details(other, "validados.cl")
    assert (discarded.status, discarded.verified) == ("DISCARDED", False)


@pytest.mark.parametrize(("report_id", "domain"), [(REPORT_ID, "otro.cl"), ("no-uuid", "antecedentes.cl")])
async def test_other_domain_or_invalid_id_is_not_found(grpc_backends: GrpcBackends, report_id: str, domain: str) -> None:
    grpc_backends.reports.add("antecedentes.cl", REPORT_ID, reports_pb2.PENDING)
    with pytest.raises(ReportNotFoundError):
        await client(grpc_backends).get_report_details(report_id, domain)


async def test_unreachable_reports_service_is_unavailable() -> None:
    unreachable = ReportsGrpcClient(GrpcConnection("127.0.0.1:1", 0.5))
    with pytest.raises(GatewayUnavailableError):
        await unreachable.get_report_details(REPORT_ID, "antecedentes.cl")
    with pytest.raises(GatewayUnavailableError, match="REPORTS_GRPC_TARGET"):
        await Gateways().reports.get_report_details(REPORT_ID, "antecedentes.cl")


async def test_tool_schema_marks_free_text_as_untrusted() -> None:
    async with Client(build_mcp_server(InMemoryBackend().gateways())) as mcp:
        tools = {t.name: t for t in (await mcp.list_tools()).tools}
        result = await mcp.call_tool("get_report_details", {"report_id": "rep_pending", "domain": "tienda.example.test"})
    tool = tools["get_report_details"]
    assert tool.input_schema["required"] == ["report_id", "domain"]
    assert "no confiable" in tool.output_schema["properties"]["description"]["description"]
    assert "no confiables" in tool.description
    assert result.is_error  # sin la identidad de la investigación no entrega datos
