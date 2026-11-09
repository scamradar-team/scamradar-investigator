"""Proveedor del modelo de lenguaje (Anthropic), configurable y reemplazable en pruebas."""

from dataclasses import dataclass
from typing import Literal, Protocol

import anthropic

ProviderState = Literal["ready", "not_configured", "invalid_credentials", "model_unavailable", "unreachable"]


@dataclass(frozen=True)
class ProviderStatus:
    """Resultado de verificar el proveedor. `detail` nunca incluye la clave."""

    state: ProviderState
    model: str
    detail: str

    @property
    def ready(self) -> bool:
        return self.state == "ready"


class ProviderNotConfiguredError(Exception):
    """No hay credenciales del proveedor; la investigación automática no puede ejecutarse."""


class LlmProvider(Protocol):
    """Contrato mínimo del proveedor usado por el agente."""

    model: str

    async def check(self) -> ProviderStatus:
        """Verifica credenciales y modelo sin generar texto (no consume tokens de salida)."""
        ...


class AnthropicProvider:
    """Proveedor real basado en el SDK oficial de Anthropic.

    La cuota y el presupuesto se controlan en la consola del proveedor; `check` solo confirma que
    la clave es válida y que el modelo configurado existe para esa cuenta.
    """

    def __init__(self, api_key: str | None, model: str, timeout_seconds: float = 20.0) -> None:
        self.model = model
        self._client = (
            anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout_seconds, max_retries=1) if api_key else None
        )

    def require_client(self) -> anthropic.AsyncAnthropic:
        """Devuelve el cliente o falla si no hay credenciales."""
        if self._client is None:
            raise ProviderNotConfiguredError("Falta ANTHROPIC_API_KEY: la investigación automática está deshabilitada.")
        return self._client

    async def check(self) -> ProviderStatus:
        if self._client is None:
            return ProviderStatus("not_configured", self.model, "Falta ANTHROPIC_API_KEY.")
        try:
            await self._client.models.retrieve(self.model)
        except anthropic.AuthenticationError:
            return ProviderStatus("invalid_credentials", self.model, "La clave del proveedor fue rechazada.")
        except anthropic.PermissionDeniedError:
            return ProviderStatus("invalid_credentials", self.model, "La clave no tiene permiso para este modelo.")
        except anthropic.NotFoundError:
            return ProviderStatus("model_unavailable", self.model, "El modelo configurado no existe para esta cuenta.")
        except anthropic.APIError:
            return ProviderStatus("unreachable", self.model, "No se pudo contactar al proveedor.")
        return ProviderStatus("ready", self.model, "Proveedor configurado.")
