"""Herramienta get_case con cliente MCP en proceso (esquema tipado y errores)."""

import pytest
from mcp import Client

from app.mcp_server.gateways import GatewayUnavailableError, Gateways, UnconfiguredCaseGateway
from app.mcp_server.server import build_mcp_server
from tests.doubles import InMemoryBackend, identity_for

pytestmark = pytest.mark.anyio


async def test_get_case_is_typed() -> None:
    async with Client(build_mcp_server(InMemoryBackend().gateways())) as client:
        tools = (await client.list_tools()).tools
    tool = next(t for t in tools if t.name == "get_case")
    assert tool.input_schema["required"] == ["case_id"]
    assert set(tool.output_schema["properties"]) >= {"case_id", "offer_text", "offer_url", "declared_seller"}


async def test_get_case_requires_actor_header() -> None:
    async with Client(build_mcp_server(InMemoryBackend().gateways())) as client:
        result = await client.call_tool("get_case", {"case_id": "case_01"})
    assert result.is_error
    assert "usuario de la investigación" in result.content[0].text


async def test_unconfigured_gateway_names_the_missing_setting() -> None:
    gateway = UnconfiguredCaseGateway()
    with pytest.raises(GatewayUnavailableError, match="ANALYSIS_GRPC_TARGET"):
        await gateway.get_case("case_01", identity_for())


async def test_default_gateways_fail_explicitly_instead_of_inventing_data() -> None:
    gateways = Gateways()
    with pytest.raises(GatewayUnavailableError):
        await gateways.analysis.get_analysis("case_01", identity_for())
    with pytest.raises(GatewayUnavailableError):
        await gateways.reports.find_domain_reports("tienda.example.test")


async def test_model_facing_tools_are_typed() -> None:
    async with Client(build_mcp_server(InMemoryBackend().gateways())) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert tools["find_domain_reports"].input_schema["required"] == ["domain"]
    assert "report" in tools["save_investigation_report"].input_schema["required"]
