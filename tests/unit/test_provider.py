"""Verificación del proveedor Anthropic sin llamadas reales (cliente simulado)."""

import anthropic
import httpx2
import pytest

from app.agent.provider import AnthropicProvider, ProviderNotConfiguredError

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
