"""Configuración de destinos gRPC y construcción de los accesos."""

import pytest
from pydantic import ValidationError

from app.grpc_clients.analysis_cases import AnalysisCasesClient
from app.grpc_clients.analysis_investigations import AnalysisInvestigationGateway
from app.grpc_clients.connection import GrpcConnection
from app.grpc_clients.factory import build_service_connections
from app.grpc_clients.reports import ReportsGrpcClient
from app.identity import InvalidIdentityError, decode_identity, encode_identity
from app.mcp_server.gateways import UnconfiguredCaseGateway, UnconfiguredReportsGateway
from tests.conftest import make_settings
from tests.doubles import identity_for

pytestmark = pytest.mark.anyio


def test_analysis_target_requires_token_and_valid_format() -> None:
    with pytest.raises(ValidationError, match="ANALYSIS_INTERNAL_TOKEN"):
        make_settings(analysis_grpc_target="analysis:50051")
    with pytest.raises(ValidationError):
        make_settings(analysis_grpc_target="http://analysis:50051", analysis_internal_token="x" * 20)


def test_empty_values_mean_not_configured() -> None:
    settings = make_settings(analysis_grpc_target="", analysis_internal_token="", reports_grpc_target="", anthropic_api_key="")
    assert (settings.analysis_grpc_target, settings.reports_grpc_target, settings.anthropic_api_key) == (None, None, None)


async def test_factory_uses_real_clients_only_for_configured_targets() -> None:
    only_reports = build_service_connections(make_settings(reports_grpc_target="reports:50052"))
    assert isinstance(only_reports.gateways.reports, ReportsGrpcClient)
    assert isinstance(only_reports.gateways.cases, UnconfiguredCaseGateway)
    both = build_service_connections(make_settings(analysis_grpc_target="analysis:50051", analysis_internal_token="t" * 20))
    assert isinstance(both.gateways.cases, AnalysisCasesClient) and both.gateways.cases is both.gateways.analysis
    assert isinstance(both.gateways.investigations, AnalysisInvestigationGateway)
    assert isinstance(both.gateways.reports, UnconfiguredReportsGateway)
    await both.close()
    await only_reports.close()


def test_metadata_includes_token_and_identity_only_when_given() -> None:
    connection = GrpcConnection("x:1", 1.0, "secreto-interno")
    assert connection.metadata() == [("x-internal-token", "secreto-interno")]
    keys = [key for key, _ in connection.metadata(identity_for())]
    assert keys == ["x-internal-token", "x-scamradar-identity"]
    assert GrpcConnection("x:1", 1.0).metadata() == []


def test_identity_round_trip_and_rejections() -> None:
    encoded = encode_identity(identity_for())
    assert set(__import__("json").loads(encoded)) == {"subjectId", "role", "correlationId", "authVersion"}
    assert decode_identity(encoded) == identity_for()
    for bad in [None, "", "x" * 2000, "{}", '{"subjectId":"a","role":"ROOT","correlationId":"c","authVersion":1}']:
        with pytest.raises(InvalidIdentityError):
            decode_identity(bad)
