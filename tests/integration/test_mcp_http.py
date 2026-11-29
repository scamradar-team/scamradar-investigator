"""Descubrimiento e invocación de herramientas con el cliente MCP real sobre Streamable HTTP."""

import httpx2
import pytest

from app.agent.mcp_client import McpToolClient, McpToolError
from tests.conftest import TEST_TOKEN, LiveServer
from tests.doubles import OTHER, identity_for

pytestmark = pytest.mark.anyio


async def test_discovers_get_case_over_http(live_server: LiveServer) -> None:
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for()) as client:
        tools = await client.list_tools()
    get_case = next(tool for tool in tools if tool["name"] == "get_case")
    assert get_case["input_schema"]["properties"]["case_id"]["type"] == "string"
    assert "no confiable" in get_case["description"]


async def test_invokes_get_case_with_structured_result(live_server: LiveServer) -> None:
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for()) as client:
        case = await client.call_tool("get_case", {"case_id": "case_01"})
    assert case["case_id"] == "case_01"
    assert case["offer_text"].startswith("Gana dinero rápido")


async def test_get_case_of_other_user_is_not_authorized(live_server: LiveServer) -> None:
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for(OTHER)) as client:
        with pytest.raises(McpToolError, match="no está autorizado"):
            await client.call_tool("get_case", {"case_id": "case_01"})


async def test_rejects_invalid_case_id(live_server: LiveServer) -> None:
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for()) as client:
        with pytest.raises(McpToolError, match="inválido"):
            await client.call_tool("get_case", {"case_id": "../../etc"})


async def test_mcp_endpoint_requires_internal_token(live_server: LiveServer) -> None:
    async with httpx2.AsyncClient() as http:
        response = await http.post(f"{live_server.url}/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert response.status_code == 401
    with pytest.raises(Exception):
        async with McpToolClient(f"{live_server.url}/mcp/", "token-incorrecto-de-24-caracteres", identity=identity_for()) as client:
            await client.list_tool_names()


async def test_dependencies_endpoint_reports_discovered_tools(live_server: LiveServer) -> None:
    async with httpx2.AsyncClient() as http:
        response = await http.get(f"{live_server.url}/health/dependencies")
    body = response.json()
    assert response.status_code == 200
    assert sorted(body["mcp_tools"]) == [
        "find_domain_reports", "find_related_cases", "get_analysis_evidence", "get_case", "get_report_details",
        "save_investigation_report",
    ]
    assert body["status"] == "ok"


async def test_analysis_evidence_and_domain_reports_over_http(live_server: LiveServer) -> None:
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for()) as client:
        analysis = await client.call_tool("get_analysis_evidence", {"case_id": "case_01"})
        reports = await client.call_tool("find_domain_reports", {"domain": "Tienda.Example.TEST"})
        with pytest.raises(McpToolError, match="Dominio inválido"):
            await client.call_tool("find_domain_reports", {"domain": "https://tienda.example.test/x"})
    assert analysis["analysis"]["evidence"][0]["evidence_id"] == "ev_code"
    assert (reports["validated_count"], reports["pending_count"]) == (1, 1)


async def test_evidence_of_other_user_is_not_authorized(live_server: LiveServer) -> None:
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for(OTHER)) as client:
        with pytest.raises(McpToolError, match="no está autorizado"):
            await client.call_tool("get_analysis_evidence", {"case_id": "case_01"})


async def test_rejects_session_without_valid_identity(live_server: LiveServer) -> None:
    from app.identity import IDENTITY_HEADER

    headers = {"Authorization": f"Bearer {TEST_TOKEN}", IDENTITY_HEADER: '{"subjectId":"x"}',
               "Accept": "application/json, text/event-stream"}
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_case", "arguments": {"case_id": "case_01"}}}
    async with httpx2.AsyncClient() as http:
        response = await http.post(f"{live_server.url}/mcp/", json=body, headers=headers)
    assert "Falta el usuario de la investigación" in response.text


async def test_report_details_over_http_requires_matching_domain(live_server: LiveServer) -> None:
    async with McpToolClient(f"{live_server.url}/mcp/", TEST_TOKEN, identity=identity_for()) as client:
        detail = await client.call_tool("get_report_details", {"report_id": "rep_pending", "domain": "Tienda.Example.test."})
        with pytest.raises(McpToolError, match="no existe para ese dominio"):
            await client.call_tool("get_report_details", {"report_id": "rep_pending", "domain": "otro.example.test"})
        with pytest.raises(McpToolError, match="inválido"):
            await client.call_tool("get_report_details", {"report_id": "../x", "domain": "tienda.example.test"})
    assert (detail["status"], detail["verified"], detail["evidence_count"]) == ("PENDING", False, 1)
