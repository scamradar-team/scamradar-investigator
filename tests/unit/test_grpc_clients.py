"""Clientes gRPC de casos, análisis y reportes contra servidores gRPC reales de prueba."""

import pytest

from app.grpc_clients.analysis_cases import AnalysisCasesClient
from app.grpc_clients.connection import GrpcConnection
from app.grpc_clients.generated import reports_pb2
from app.grpc_clients.reports import ReportsGrpcClient
from app.mcp_server.gateways import CaseNotFoundError, GatewayUnavailableError
from tests.conftest import GrpcBackends
from tests.doubles import OTHER, OWNER, identity_for
from tests.grpc_fakes import ANALYSIS_TOKEN

pytestmark = pytest.mark.anyio


def cases_client(backends: GrpcBackends, token: str = ANALYSIS_TOKEN) -> AnalysisCasesClient:
    return AnalysisCasesClient(GrpcConnection(backends.target, 2.0, token))


async def test_get_case_maps_fields_and_sends_identity(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Paga hoy", "https://www.tienda.cl/x", "tienda.cl")
    case = await cases_client(grpc_backends).get_case(case_id, identity_for())
    assert (case.case_id, case.offer_text, case.offer_url, case.domain) == (case_id, "Paga hoy", "https://www.tienda.cl/x", "tienda.cl")
    assert case.declared_seller == "Vendedor X"


async def test_case_without_url_has_no_domain(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Sin enlace")
    case = await cases_client(grpc_backends).get_case(case_id, identity_for())
    assert case.offer_url is None and case.domain is None


@pytest.mark.parametrize("case_ref", ["owned_by_other", "missing"])
async def test_other_users_or_missing_case_is_not_found(grpc_backends: GrpcBackends, case_ref: str) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x") if case_ref == "owned_by_other" else "00000000-0000-4000-8000-000000000000"
    with pytest.raises(CaseNotFoundError):
        await cases_client(grpc_backends).get_case(case_id, identity_for(OTHER))


async def test_get_analysis_maps_rules_and_evidence(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Envía el código")
    analysis = await cases_client(grpc_backends).get_analysis(case_id, identity_for())
    assert analysis is not None
    assert (analysis.score, analysis.band, analysis.rules_version) == (40, "MEDIUM", "1.0.0")
    assert analysis.evidence[0].excerpt == "envía el código"
    assert analysis.activated_rules[0].evidence_ids == [analysis.evidence[0].evidence_id]


async def test_missing_analysis_is_none(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    del grpc_backends.cases.analyses[case_id]
    assert await cases_client(grpc_backends).get_analysis(case_id, identity_for()) is None


async def test_wrong_internal_token_is_reported_as_unavailable(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    with pytest.raises(GatewayUnavailableError, match="autenticación interna"):
        await cases_client(grpc_backends, token="otro-token-incorrecto").get_case(case_id, identity_for())


async def test_non_uuid_identity_is_rejected_by_analysis(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    with pytest.raises(GatewayUnavailableError):
        await cases_client(grpc_backends).get_case(case_id, identity_for("no-es-uuid"))


async def test_unreachable_service_is_unavailable() -> None:
    client = AnalysisCasesClient(GrpcConnection("127.0.0.1:1", 0.5, ANALYSIS_TOKEN))
    with pytest.raises(GatewayUnavailableError, match="no está disponible"):
        await client.get_case("c", identity_for())


async def test_reports_keeps_minimal_projection(grpc_backends: GrpcBackends) -> None:
    grpc_backends.reports.add("antecedentes.cl", "r-ok", reports_pb2.VALIDATED)
    grpc_backends.reports.add("antecedentes.cl", "r-pend", reports_pb2.PENDING)
    grpc_backends.reports.add("antecedentes.cl", "r-desc", reports_pb2.DISCARDED)
    client = ReportsGrpcClient(GrpcConnection(grpc_backends.target, 2.0))
    reports = await client.find_domain_reports("antecedentes.cl")
    assert [(r.report_id, r.status) for r in reports] == [("r-ok", "VALIDATED"), ("r-pend", "PENDING")]
    assert "description" not in reports[0].model_dump()
    assert await client.find_domain_reports("sin-reportes.cl") == []
    with pytest.raises(GatewayUnavailableError, match="rechazó el dominio"):
        await client.find_domain_reports("localhost")
