"""find_related_cases: coincidencias normalizadas, solo casos propios, paginación de ListCases y herramienta MCP."""

import pytest

from app.agent.mcp_client import McpToolClient, McpToolError
from app.grpc_clients import analysis_cases
from app.grpc_clients.analysis_cases import AnalysisCasesClient
from app.grpc_clients.connection import GrpcConnection
from app.mcp_server.gateways import CaseNotFoundError, GatewayUnavailableError, Gateways
from app.mcp_server.related_cases import find_related, normalize_seller
from app.mcp_server.views import CaseView
from tests.conftest import TEST_TOKEN, GrpcBackends, LiveServer
from tests.doubles import OTHER, OWNER, identity_for
from tests.grpc_fakes import ANALYSIS_TOKEN

pytestmark = pytest.mark.anyio


def case(case_id: str, created: str, domain: str | None = None, seller: str | None = None) -> CaseView:
    return CaseView(case_id=case_id, offer_text="x", domain=domain, declared_seller=seller, created_at=created)


def test_matching_is_normalized_excludes_target_and_orders_by_date() -> None:
    target = case("t", "2026-11-28T10:00:00Z", "tienda.cl", "  Tienda   SPA ")
    others = [case("t", "2026-11-28T10:00:00Z", "tienda.cl", "Tienda SPA"),
              case("a", "2026-11-01T00:00:00Z", "TIENDA.cl.", None), case("b", "2026-11-20T00:00:00Z", "otra.cl", "tienda spa"),
              case("c", "2026-11-25T00:00:00Z", "tienda.cl", "TIENDA SPA"), case("d", "2026-11-26T00:00:00Z", "otra.cl", "Otra")]
    related = find_related(target, others)
    assert [(r.case_id, r.matches) for r in related] == [
        ("c", ["DOMAIN", "DECLARED_SELLER"]), ("b", ["DECLARED_SELLER"]), ("a", ["DOMAIN"])]
    assert find_related(case("x", "2026-11-28T00:00:00Z"), others) == []  # sin dominio ni vendedor no hay coincidencias
    assert len(find_related(target, [case(str(i), f"2026-11-{i + 1:02d}T00:00:00Z", "tienda.cl") for i in range(20)])) == 10
    assert normalize_seller("   ") is None


def client(backends: GrpcBackends) -> AnalysisCasesClient:
    return AnalysisCasesClient(GrpcConnection(backends.target, 2.0, ANALYSIS_TOKEN))


async def test_grpc_client_pages_own_cases_only(grpc_backends: GrpcBackends, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(analysis_cases, "PAGE_SIZE", 2)
    domain = "relacionados.cl"
    target = grpc_backends.cases.add_case(OWNER, "Oferta", f"https://{domain}/a", domain)
    mine = [grpc_backends.cases.add_case(OWNER, "Otra", f"https://{domain}/b", domain) for _ in range(3)]
    foreign = grpc_backends.cases.add_case(OTHER, "Ajena", f"https://{domain}/c", domain)
    for minute, case_id in enumerate([target, *mine, foreign]):  # más recientes que los demás casos del servidor compartido
        stored = grpc_backends.cases.cases[case_id][1]
        stored.created_at, stored.declared_seller = f"2026-11-28T12:{minute:02d}:00Z", "Vendedor único relacionados"
    related = await client(grpc_backends).find_related_cases(target, identity_for())
    ids = {r.case_id for r in related}
    assert set(mine) <= ids and target not in ids and foreign not in ids
    assert [r.matches for r in related if r.case_id in mine] == [["DOMAIN", "DECLARED_SELLER"]] * 3


async def test_grpc_client_errors(grpc_backends: GrpcBackends) -> None:
    foreign = grpc_backends.cases.add_case(OTHER, "Ajena")
    with pytest.raises(CaseNotFoundError):
        await client(grpc_backends).find_related_cases(foreign, identity_for())
    with pytest.raises(GatewayUnavailableError):
        await AnalysisCasesClient(GrpcConnection("127.0.0.1:1", 0.5, ANALYSIS_TOKEN)).find_related_cases(foreign, identity_for())
    with pytest.raises(GatewayUnavailableError, match="ANALYSIS_GRPC_TARGET"):
        await Gateways().cases.find_related_cases("case_01", identity_for())


async def test_tool_over_http_is_scoped_to_the_user(live_server: LiveServer) -> None:
    for case_id in ("rel_a", "rel_b"):
        live_server.backend.add_case(case_id, OWNER, "Oferta", "https://relacionado.example.test/x")
        live_server.backend.cases[case_id][1].domain = "relacionado.example.test"
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for()) as mcp:
        result = await mcp.call_tool("find_related_cases", {"case_id": "rel_a"})
        with pytest.raises(McpToolError, match="inválido"):
            await mcp.call_tool("find_related_cases", {"case_id": "../x"})
    assert [(r["case_id"], r["matches"]) for r in result["related"]] == [("rel_b", ["DOMAIN"])]
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for(OTHER)) as mcp:
        with pytest.raises(McpToolError, match="no está autorizado"):
            await mcp.call_tool("find_related_cases", {"case_id": "rel_a"})
