"""Configuración del investigador, leída desde variables de entorno (ver .env.example)."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables de entorno del servicio.

    Las credenciales usan SecretStr para que no aparezcan al imprimir o registrar la configuración.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Proveedor del modelo. La clave es opcional: sin ella el servicio arranca, pero informa
    # que el proveedor no está configurado y el análisis por reglas sigue disponible.
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    provider_timeout_seconds: float = Field(default=20.0, gt=0, le=120)

    # Servidor MCP (Streamable HTTP). El token protege el endpoint interno /mcp.
    mcp_internal_token: SecretStr = Field(min_length=24)
    mcp_server_url: str = "http://127.0.0.1:8000/mcp/"
    mcp_allowed_hosts: list[str] = ["127.0.0.1:*", "localhost:*"]
    mcp_timeout_seconds: float = Field(default=10.0, gt=0, le=60)

    # Token con el que el BFF se autentica en la entrada REST /v1/investigations.
    bff_internal_token: SecretStr = Field(min_length=24)

    # Servicio de análisis (gRPC). Sin valor, get_case informa que la integración no está disponible.
    analysis_grpc_target: str | None = None

    # Límites del agente: pasos, tiempo total, tamaño de cada resultado de herramienta y de la salida.
    agent_max_steps: int = Field(default=8, ge=1, le=20)
    agent_timeout_seconds: float = Field(default=60.0, gt=0, le=300)
    agent_max_input_chars: int = Field(default=8000, ge=100, le=50000)
    agent_max_output_tokens: int = Field(default=2000, ge=256, le=8000)
    max_concurrent_investigations: int = Field(default=2, ge=1, le=10)


@lru_cache
def get_settings() -> Settings:
    """Devuelve la configuración del proceso (se lee una sola vez)."""
    return Settings()  # type: ignore[call-arg]
