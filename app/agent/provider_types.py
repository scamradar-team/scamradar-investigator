"""Tipos compartidos entre el agente y los proveedores del modelo (reales o simulados)."""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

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


@dataclass(frozen=True)
class ToolCall:
    """Herramienta que el modelo pide ejecutar."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ModelTurn:
    """Respuesta del modelo en un paso: texto, herramientas pedidas y bloques para el historial."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    content: list[dict[str, Any]] = field(default_factory=list)


class ProviderNotConfiguredError(Exception):
    """No hay credenciales del proveedor; la investigación automática no puede ejecutarse."""


class ProviderUnavailableError(Exception):
    """El proveedor rechazó la solicitud o no respondió. El mensaje no incluye datos sensibles."""


class LlmProvider(Protocol):
    """Contrato del proveedor usado por el agente."""

    model: str

    async def check(self) -> ProviderStatus:
        """Verifica credenciales y modelo sin generar texto."""
        ...

    async def complete(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]], max_tokens: int
    ) -> ModelTurn:
        """Genera el siguiente paso del agente.

        Args:
            messages: historial interno de texto, llamadas y resultados; cada adaptador
                conserva los metadatos de su proveedor al convertirlos.
            tools: definiciones `{name, description, input_schema}`.
        Raises:
            ProviderNotConfiguredError, ProviderUnavailableError.
        """
        ...
