"""Pruebas del adaptador Gemini sin solicitudes a la API real."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from google.genai import errors, types

from app.agent.gemini_provider import GeminiProvider
from app.agent.provider_types import ProviderNotConfiguredError, ProviderUnavailableError

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _provider(monkeypatch: pytest.MonkeyPatch, *, error: Exception | None = None):
    client = SimpleNamespace(models=SimpleNamespace(
        get=AsyncMock(side_effect=error), generate_content=AsyncMock(side_effect=error),
    ), aclose=AsyncMock())
    constructor = Mock(return_value=SimpleNamespace(aio=client))
    monkeypatch.setattr("app.agent.gemini_provider.genai.Client", constructor)
    return GeminiProvider("gemini-secreto", "modelo-prueba", 3.25), client, constructor


async def test_missing_key_does_not_create_client() -> None:
    provider = GeminiProvider(None, "modelo-prueba")
    status = await provider.check()
    assert status.state == "not_configured"
    with pytest.raises(ProviderNotConfiguredError):
        provider.require_client()


@pytest.mark.parametrize(
    ("code", "state"),
    [(403, "invalid_credentials"), (404, "model_unavailable"), (429, "unreachable")],
)
async def test_check_maps_http_errors_without_leaking_details(code: int, state: str, monkeypatch) -> None:
    error = errors.APIError(code=code, response_json={"message": "gemini-secreto"})
    provider, client, _ = _provider(monkeypatch, error=error)
    status = await provider.check()
    assert status.state == state
    assert "gemini-secreto" not in status.detail
    client.models.get.assert_awaited_once_with(model="modelo-prueba")


async def test_client_uses_timeout_and_single_attempt(monkeypatch) -> None:
    _, _, constructor = _provider(monkeypatch)
    options = constructor.call_args.kwargs["http_options"]
    assert isinstance(options, types.HttpOptions)
    assert options.timeout == 3250
    assert options.retry_options.attempts == 1


async def test_complete_sends_tools_without_automatic_execution_and_honors_limit(monkeypatch) -> None:
    provider, client, _ = _provider(monkeypatch)
    client.models.generate_content.return_value = types.GenerateContentResponse.model_validate(
        {"candidates": [{"content": {"parts": [{"text": "Listo"}]}}]}
    )
    await provider.complete("instrucción", [{"role": "user", "content": "hola"}], [
        {"name": "get_case", "description": "Consulta", "input_schema": {"type": "object"}},
    ], 123)
    kwargs = client.models.generate_content.call_args.kwargs
    config = kwargs["config"]
    assert config.max_output_tokens == 123
    assert config.tool_config.function_calling_config.mode == "ANY"
    assert config.automatic_function_calling.disable is True
    assert config.tools[0].function_declarations[0].name == "get_case"


async def test_complete_converts_real_sdk_function_call(monkeypatch) -> None:
    provider, client, _ = _provider(monkeypatch)
    response = types.GenerateContentResponse.model_validate({"candidates": [{"content": {
        "parts": [{"function_call": {"id": "call-1", "name": "get_case", "args": {"case_id": "c1"}}}]
    }}]})
    client.models.generate_content.return_value = response
    turn = await provider.complete("s", [], [], 200)
    assert [(call.id, call.name, call.arguments) for call in turn.tool_calls] == [
        ("call-1", "get_case", {"case_id": "c1"})
    ]


async def test_complete_sanitizes_provider_exception_and_missing_key(monkeypatch) -> None:
    provider, _, _ = _provider(monkeypatch, error=RuntimeError("gemini-secreto"))
    with pytest.raises(ProviderUnavailableError) as caught:
        await provider.complete("s", [], [], 200)
    assert "gemini-secreto" not in str(caught.value)
    with pytest.raises(ProviderNotConfiguredError):
        await GeminiProvider(None, "modelo").complete("s", [], [], 200)


async def test_aclose_closes_sdk_client(monkeypatch) -> None:
    provider, client, _ = _provider(monkeypatch)
    await provider.aclose()
    client.aclose.assert_awaited_once()
