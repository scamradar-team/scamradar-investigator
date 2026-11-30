"""Proveedor Gemini con SDK oficial, herramientas declarativas y ejecución MCP externa."""
from google import genai
from google.genai import errors, types

from app.agent.gemini_messages import to_contents, to_turn
from app.agent.provider_types import ModelTurn, ProviderNotConfiguredError, ProviderStatus, ProviderUnavailableError


class GeminiProvider:
    """Una solicitud por paso, sin ejecución automática de funciones ni búsquedas externas."""

    def __init__(self, api_key: str | None, model: str, timeout_seconds: float = 20.0):
        self.model = model
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(
            api_version="v1beta", timeout=int(timeout_seconds * 1000),
            retry_options=types.HttpRetryOptions(attempts=1),
        )).aio if api_key else None

    def require_client(self):
        """Devuelve el cliente o informa que falta la clave sin mostrar su valor."""
        if self._client is None:
            raise ProviderNotConfiguredError("Falta GEMINI_API_KEY: la investigación automática está deshabilitada.")
        return self._client

    async def check(self) -> ProviderStatus:
        """Consulta metadatos del modelo; no genera texto ni comprueba saldo disponible."""
        if self._client is None:
            return ProviderStatus("not_configured", self.model, "Falta GEMINI_API_KEY.")
        try:
            await self._client.models.get(model=self.model)
        except errors.APIError as error:
            if error.code in (400, 401, 403):
                return ProviderStatus("invalid_credentials", self.model, "No se autorizó el acceso al modelo configurado.")
            if error.code == 404:
                return ProviderStatus("model_unavailable", self.model, "El modelo configurado no está disponible.")
            return ProviderStatus("unreachable", self.model, "No se pudo contactar al proveedor.")
        except Exception:
            return ProviderStatus("unreachable", self.model, "No se pudo contactar al proveedor.")
        return ProviderStatus("ready", self.model, "Proveedor configurado; cuota sujeta a la cuenta.")

    async def complete(self, system: str, messages: list[dict], tools: list[dict], max_tokens: int) -> ModelTurn:
        """Genera el próximo turno; solo el agente invoca las herramientas MCP autorizadas."""
        client = self.require_client()
        declarations = [types.FunctionDeclaration(name=item["name"], description=item.get("description", ""),
                        parameters_json_schema=item["input_schema"]) for item in tools]
        config = types.GenerateContentConfig(
            system_instruction=system, max_output_tokens=max_tokens,
            tools=[types.Tool(function_declarations=declarations)],
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="ANY")),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        try:
            response = await client.models.generate_content(model=self.model, contents=to_contents(messages), config=config)
            return to_turn(response)
        except ProviderUnavailableError:
            raise
        except Exception:
            raise ProviderUnavailableError("El proveedor no pudo completar el paso de investigación.") from None

    async def aclose(self):
        """Libera las conexiones del SDK al detener la aplicación."""
        if self._client is not None:
            await self._client.aclose()
