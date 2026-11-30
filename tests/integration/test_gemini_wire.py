"""Contrato HTTP del SDK real con transporte simulado; no accede al proveedor externo."""
import base64
import json

import httpx2
import pytest
from google import genai

from app.agent.gemini_provider import GeminiProvider


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_sdk_round_trip_preserves_signatures_and_correlated_tool_results(monkeypatch):
    requests = []
    signature = base64.b64encode(b"synthetic-signature").decode()

    def respond(request):
        requests.append(json.loads(request.content))
        name = "get_case" if len(requests) == 1 else "submit_report"
        return httpx2.Response(200, json={"candidates": [{"content": {"role": "model", "parts": [{
            "functionCall": {"name": name, "args": {"case_id": "case_01"}, "id": "call-1"},
            "thoughtSignature": signature,
        }]}, "finishReason": "STOP"}]})

    actual_client = genai.Client
    transport = httpx2.AsyncClient(transport=httpx2.MockTransport(respond))

    def create_client(**kwargs):
        kwargs["http_options"].httpx_async_client = transport
        return actual_client(**kwargs)

    monkeypatch.setattr("app.agent.gemini_provider.genai.Client", create_client)
    provider = GeminiProvider("synthetic-test-key", "gemini-3.5-flash-lite")
    messages = [{"role": "user", "content": "Investiga el caso case_01."}]
    tools = [{"name": "get_case", "description": "Consulta", "input_schema": {
        "type": "object", "properties": {"case_id": {"type": "string"}}, "required": ["case_id"],
    }}]
    try:
        first = await provider.complete("Usa solo evidencias recibidas.", messages, tools, 500)
        messages += [{"role": "assistant", "content": first.content}, {"role": "user", "content": [{
            "type": "tool_result", "tool_use_id": first.tool_calls[0].id, "content": "Datos sintéticos.",
        }]}]
        second = await provider.complete("Usa solo evidencias recibidas.", messages, tools, 500)
    finally:
        await provider.aclose()
    assert len(requests) == 2
    assert first.tool_calls[0].name == "get_case"
    assert second.tool_calls[0].name == "submit_report"
    assert requests[0]["contents"][0]["parts"] == [{"text": "Investiga el caso case_01."}]
    assert requests[1]["contents"][1]["parts"][0]["thoughtSignature"] == signature
    result = requests[1]["contents"][2]["parts"][0]["functionResponse"]
    assert result == {"id": "call-1", "name": "get_case", "response": {"result": "Datos sintéticos."}}
    assert requests[0]["generationConfig"]["maxOutputTokens"] == 500
    assert requests[0]["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
