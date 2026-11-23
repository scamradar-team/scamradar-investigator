"""Proveedor real del modelo de lenguaje (SDK oficial de Anthropic), con modelo configurable."""

from typing import Any

import anthropic

from app.agent.provider_types import (
    ModelTurn,
    ProviderNotConfiguredError,
    ProviderStatus,
    ProviderUnavailableError,
    ToolCall,
)


def _to_turn(message: Any) -> ModelTurn:
    """Convierte la respuesta del SDK en un ModelTurn, conservando solo texto y uso de herramientas."""
    texts: list[str] = []
    calls: list[ToolCall] = []
    content: list[dict[str, Any]] = []
    for block in message.content:
        if block.type == "text":
            texts.append(block.text)
            content.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            arguments = dict(block.input) if isinstance(block.input, dict) else {}
            calls.append(ToolCall(id=block.id, name=block.name, arguments=arguments))
            content.append({"type": "tool_use", "id": block.id, "name": block.name, "input": arguments})
    return ModelTurn(text="\n".join(texts), tool_calls=calls, content=content)


class AnthropicProvider:
    """Proveedor basado en el SDK de Anthropic.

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

    async def complete(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]], max_tokens: int
    ) -> ModelTurn:
        client = self.require_client()
        try:
            message = await client.messages.create(
                model=self.model, max_tokens=max_tokens, system=system, messages=messages, tools=tools  # type: ignore[arg-type]
            )
        except anthropic.APIError as exc:
            raise ProviderUnavailableError(f"El proveedor no respondió correctamente ({type(exc).__name__}).") from exc
        return _to_turn(message)
