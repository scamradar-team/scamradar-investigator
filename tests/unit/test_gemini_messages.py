"""Pruebas de conversión usando los tipos oficiales de Gemini."""

import pytest
from google.genai import types

from app.agent.gemini_messages import to_contents, to_turn
from app.agent.provider_types import ProviderUnavailableError


def _response(*parts):
    return types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(parts=list(parts)))])


def test_turn_preserves_order_signature_and_hides_thought_text():
    signature = b"signature-bytes"
    result = to_turn(_response(
        types.Part(text="listo"),
        types.Part(text="razonamiento oculto", thought=True),
        types.Part(function_call=types.FunctionCall(name="lookup", args={"id": 4}, id="sdk-id"), thought_signature=signature),
    ))
    assert result.text == "listo"
    assert result.tool_calls[0].id == "sdk-id"
    assert [part["type"] for part in result.content] == ["text", "gemini_part", "tool_use"]
    assert result.content[2]["gemini_part"]["thought_signature"] == signature


def test_complete_tool_history_keeps_original_ids_and_signatures():
    calls = [
        types.Part(function_call=types.FunctionCall(name="get_case", args={"case_id": "C-1"}, id="provider-1"), thought_signature=b"sig-1"),
        types.Part(function_call=types.FunctionCall(name="submit_report", args={"summary": "hecho"}, id="provider-2"), thought_signature=b"sig-2"),
    ]
    turns = [to_turn(_response(call)) for call in calls]
    history = [
        {"role": "assistant", "content": turns[0].content},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": turns[0].tool_calls[0].id, "content": "caso cargado"}]},
        {"role": "assistant", "content": turns[1].content},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": turns[1].tool_calls[0].id, "content": "informe guardado"}]},
    ]
    contents = to_contents(history)
    assert contents[0].role == "model"
    assert contents[0].parts[0].thought_signature == b"sig-1"
    assert contents[1].parts[0].function_response.id == "provider-1"
    assert contents[1].parts[0].function_response.response == {"result": "caso cargado"}
    assert contents[2].parts[0].function_call.name == "submit_report"
    assert contents[3].parts[0].function_response.id == "provider-2"


def test_string_content_is_one_text_part_and_error_result_maps_to_error():
    contents = to_contents([
        {"role": "user", "content": "inicio"},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "local", "name": "lookup", "input": {}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "local", "content": "falló", "is_error": True}]},
    ])
    assert len(contents[0].parts) == 1
    assert contents[0].parts[0].text == "inicio"
    assert contents[2].parts[0].function_response.response == {"error": "falló"}
    assert contents[2].parts[0].function_response.id is None


@pytest.mark.parametrize("response", [
    types.GenerateContentResponse(candidates=[]),
    _response(types.Part()),
    types.GenerateContentResponse(candidates=[types.Candidate(content=None)]),
])
def test_invalid_response_raises_generic_error(response):
    with pytest.raises(ProviderUnavailableError, match="respuesta válida") as error:
        to_turn(response)
    assert error.value.__cause__ is None


def test_orphan_tool_result_is_rejected():
    with pytest.raises(ProviderUnavailableError, match="historial"):
        to_contents([{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "missing", "content": "x"}]}])
