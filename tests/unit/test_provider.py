"""Verificación del proveedor Anthropic sin llamadas reales (cliente simulado)."""

import anthropic
import httpx2
import pytest

from app.agent.provider import AnthropicProvider
from app.agent.provider_types import ProviderNotConfiguredError, ProviderUnavailableError

pytestmark = pytest.mark.anyio


def _error(cls: type[anthropic.APIStatusError], status: int) -> anthropic.APIStatusError:
    request = httpx2.Request("GET", "https://api.anthropic.com/v1/models/x")
    return cls("error", response=httpx2.Response(status, request=request), body=None)


class _Models:
    def __init__(self, error: Exception | None) -> None:
        self.error = error
        self.calls: list[str] = []

    async def retrieve(self, model: str) -> object:
        self.calls.append(model)
        if self.error:
            raise self.error
        return {"id": model}


def _provider(error: Exception | None = None) -> tuple[AnthropicProvider, _Models]:
    provider = AnthropicProvider(api_key="sk-ant-prueba", model="modelo-x")
    models = _Models(error)
    provider._client.models = models  # type: ignore[union-attr, assignment]
    return provider, models


async def test_without_key_reports_not_configured() -> None:
    provider = AnthropicProvider(api_key=None, model="modelo-x")
    status = await provider.check()
    assert (status.state, status.ready) == ("not_configured", False)
    with pytest.raises(ProviderNotConfiguredError):
        provider.require_client()


async def test_ready_when_model_exists() -> None:
    provider, models = _provider()
    status = await provider.check()
    assert status.ready and models.calls == ["modelo-x"]
    assert provider.require_client() is not None


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (_error(anthropic.AuthenticationError, 401), "invalid_credentials"),
        (_error(anthropic.PermissionDeniedError, 403), "invalid_credentials"),
        (_error(anthropic.NotFoundError, 404), "model_unavailable"),
        (_error(anthropic.InternalServerError, 500), "unreachable"),
    ],
)
async def test_maps_provider_errors(error: Exception, state: str) -> None:
    provider, _ = _provider(error)
    status = await provider.check()
    assert status.state == state
    assert "sk-ant" not in status.detail


class _Messages:
    def __init__(self, result: object) -> None:
        self.result = result
        self.kwargs: dict[str, object] = {}

    async def create(self, **kwargs: object) -> object:
        self.kwargs = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


async def test_complete_maps_text_and_tool_use_blocks() -> None:
    from types import SimpleNamespace as NS

    provider, _ = _provider()
    message = NS(content=[
        NS(type="text", text="Revisaré el caso."),
        NS(type="tool_use", id="tu_1", name="get_case", input={"case_id": "c1"}),
        NS(type="thinking", thinking="se ignora"),
    ])
    messages = _Messages(message)
    provider._client.messages = messages  # type: ignore[union-attr, assignment]
    turn = await provider.complete("sistema", [{"role": "user", "content": "hola"}], [], 500)
    assert turn.text == "Revisaré el caso."
    assert [(c.name, c.arguments) for c in turn.tool_calls] == [("get_case", {"case_id": "c1"})]
    assert [b["type"] for b in turn.content] == ["text", "tool_use"]
    assert messages.kwargs["model"] == "modelo-x" and messages.kwargs["max_tokens"] == 500


async def test_complete_wraps_provider_errors_without_leaking_details() -> None:
    provider, _ = _provider()
    provider._client.messages = _Messages(_error(anthropic.RateLimitError, 429))  # type: ignore[union-attr, assignment]
    with pytest.raises(ProviderUnavailableError, match="RateLimitError"):
        await provider.complete("s", [], [], 100)
    with pytest.raises(ProviderNotConfiguredError):
        await AnthropicProvider(api_key=None, model="m").complete("s", [], [], 100)
