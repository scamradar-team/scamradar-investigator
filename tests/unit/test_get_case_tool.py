"""Herramienta get_case con cliente MCP en proceso (esquema tipado y errores)."""

import pytest
from mcp import Client

from app.mcp_server.gateways import UnconfiguredCaseGateway
from app.mcp_server.server import build_mcp_server
from tests.conftest import InMemoryCaseGateway

pytestmark = pytest.mark.anyio


async def test_get_case_is_typed() -> None:
    async with Client(build_mcp_server(InMemoryCaseGateway())) as client:
        tools = (await client.list_tools()).tools
    tool = next(t for t in tools if t.name == "get_case")
    assert tool.input_schema["required"] == ["case_id"]
    assert set(tool.output_schema["properties"]) >= {"case_id", "offer_text", "offer_url", "declared_seller"}


async def test_get_case_requires_actor_header() -> None:
    async with Client(build_mcp_server(InMemoryCaseGateway())) as client:
        result = await client.call_tool("get_case", {"case_id": "case_01"})
    assert result.is_error
    assert "usuario de la investigación" in result.content[0].text


async def test_unconfigured_gateway_reports_pending_integration() -> None:
    gateway = UnconfiguredCaseGateway()
    with pytest.raises(Exception, match="SR-T003"):
        await gateway.get_case("case_01", "user_01")
