"""Descubrimiento e invocación de herramientas con el cliente MCP real sobre Streamable HTTP."""

import httpx2
import pytest

from app.agent.mcp_client import McpToolClient, McpToolError
from tests.conftest import OWNER, TEST_TOKEN

pytestmark = pytest.mark.anyio


async def test_discovers_get_case_over_http(live_server: str) -> None:
    async with McpToolClient(f"{live_server}/mcp/", TEST_TOKEN, actor_user_id=OWNER) as client:
        tools = await client.list_tools()
    get_case = next(tool for tool in tools if tool["name"] == "get_case")
    assert get_case["input_schema"]["properties"]["case_id"]["type"] == "string"
    assert "no confiable" in get_case["description"]


async def test_invokes_get_case_with_structured_result(live_server: str) -> None:
    async with McpToolClient(f"{live_server}/mcp/", TEST_TOKEN, actor_user_id=OWNER) as client:
        case = await client.call_tool("get_case", {"case_id": "case_01"})
    assert case["case_id"] == "case_01"
    assert case["offer_text"] == "Gana dinero rápido"


async def test_get_case_of_other_user_is_not_authorized(live_server: str) -> None:
    async with McpToolClient(f"{live_server}/mcp/", TEST_TOKEN, actor_user_id="otro") as client:
        with pytest.raises(McpToolError, match="no está autorizado"):
            await client.call_tool("get_case", {"case_id": "case_01"})


async def test_rejects_invalid_case_id(live_server: str) -> None:
    async with McpToolClient(f"{live_server}/mcp/", TEST_TOKEN, actor_user_id=OWNER) as client:
        with pytest.raises(McpToolError, match="inválido"):
            await client.call_tool("get_case", {"case_id": "../../etc"})


async def test_mcp_endpoint_requires_internal_token(live_server: str) -> None:
    async with httpx2.AsyncClient() as http:
        response = await http.post(f"{live_server}/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert response.status_code == 401
    with pytest.raises(Exception):
        async with McpToolClient(f"{live_server}/mcp/", "token-incorrecto-de-24-caracteres", actor_user_id=OWNER) as client:
            await client.list_tool_names()


async def test_dependencies_endpoint_reports_discovered_tools(live_server: str) -> None:
    async with httpx2.AsyncClient() as http:
        response = await http.get(f"{live_server}/health/dependencies")
    body = response.json()
    assert response.status_code == 200
    assert body["mcp_tools"] == ["get_case"]
    assert body["status"] == "ok"
