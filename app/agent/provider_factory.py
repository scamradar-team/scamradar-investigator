"""Selecciona un solo proveedor explícito, sin cambios automáticos que consuman otra cuenta."""
from app.agent.gemini_provider import GeminiProvider
from app.agent.provider import AnthropicProvider
from app.agent.provider_types import LlmProvider
from app.config import Settings


def build_provider(settings: Settings) -> LlmProvider:
    """Construye el proveedor configurado; una clave ausente mantiene el servicio degradado."""
    if settings.llm_provider == "gemini":
        key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else None
        return GeminiProvider(key, settings.gemini_model, settings.provider_timeout_seconds)
    key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
    return AnthropicProvider(key, settings.anthropic_model, settings.provider_timeout_seconds)
