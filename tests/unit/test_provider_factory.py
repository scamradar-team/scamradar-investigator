"""Pruebas de selección explícita del proveedor configurado."""

from types import SimpleNamespace
from unittest.mock import Mock

from pydantic import SecretStr

from app.agent import provider_factory


def _settings(**overrides: object) -> SimpleNamespace:
    values = {
        "llm_provider": "gemini",
        "gemini_api_key": SecretStr("gemini-secret"),
        "gemini_model": "gemini-model",
        "anthropic_api_key": SecretStr("anthropic-secret"),
        "anthropic_model": "anthropic-model",
        "provider_timeout_seconds": 4.5,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_factory_defaults_to_gemini(monkeypatch) -> None:
    gemini = Mock(return_value=object())
    anthropic = Mock(return_value=object())
    monkeypatch.setattr(provider_factory, "GeminiProvider", gemini)
    monkeypatch.setattr(provider_factory, "AnthropicProvider", anthropic)
    settings = _settings()
    result = provider_factory.build_provider(settings)
    gemini.assert_called_once_with("gemini-secret", "gemini-model", 4.5)
    anthropic.assert_not_called()
    assert result is gemini.return_value


def test_factory_uses_anthropic_only_when_explicit(monkeypatch) -> None:
    gemini = Mock(return_value=object())
    anthropic = Mock(return_value=object())
    monkeypatch.setattr(provider_factory, "GeminiProvider", gemini)
    monkeypatch.setattr(provider_factory, "AnthropicProvider", anthropic)
    settings = _settings(llm_provider="anthropic")
    result = provider_factory.build_provider(settings)
    anthropic.assert_called_once_with("anthropic-secret", "anthropic-model", 4.5)
    gemini.assert_not_called()
    assert result is anthropic.return_value


def test_missing_gemini_key_does_not_fall_back_to_anthropic(monkeypatch) -> None:
    gemini = Mock(return_value=object())
    anthropic = Mock(return_value=object())
    monkeypatch.setattr(provider_factory, "GeminiProvider", gemini)
    monkeypatch.setattr(provider_factory, "AnthropicProvider", anthropic)
    settings = _settings(gemini_api_key=None, anthropic_api_key=SecretStr("anthropic-secret"))
    result = provider_factory.build_provider(settings)
    gemini.assert_called_once_with(None, "gemini-model", 4.5)
    anthropic.assert_not_called()
    assert result is gemini.return_value
