"""Configuración del investigador, leída desde variables de entorno (ver .env.example)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables de entorno del servicio.

    Las credenciales usan SecretStr para que no aparezcan al imprimir o registrar la configuración.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Proveedor del modelo. La clave es opcional: sin ella el servicio arranca, pero informa
    # que el proveedor no está configurado y el análisis por reglas sigue disponible.
    llm_provider: Literal["gemini", "anthropic"] = "gemini"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = Field(default="gemini-3.5-flash-lite", min_length=1, max_length=128)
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

    # Servicios por gRPC. Sin destino, las herramientas informan que la integración no está configurada.
    analysis_grpc_target: str | None = Field(default=None, pattern=r"^[A-Za-z0-9.-]+:[0-9]{1,5}$")
    analysis_internal_token: SecretStr | None = Field(default=None, min_length=16)
    reports_grpc_target: str | None = Field(default=None, pattern=r"^[A-Za-z0-9.-]+:[0-9]{1,5}$")
    grpc_timeout_seconds: float = Field(default=5.0, gt=0, le=30)

    # Límites del agente: pasos, tiempo total, tamaño de cada resultado de herramienta y de la salida.
    agent_max_steps: int = Field(default=8, ge=1, le=20)
    agent_timeout_seconds: float = Field(default=60.0, gt=0, le=300)
    agent_max_input_chars: int = Field(default=8000, ge=100, le=50000)
    agent_max_output_tokens: int = Field(default=2000, ge=256, le=8000)
    max_concurrent_investigations: int = Field(default=2, ge=1, le=10)

    @field_validator("analysis_grpc_target", "analysis_internal_token", "reports_grpc_target",
                     "anthropic_api_key", "gemini_api_key", mode="before")
    @classmethod
    def _empty_as_none(cls, value: object) -> object:
        """Una variable vacía en .env equivale a no configurarla."""
        return None if value == "" else value

    @model_validator(mode="after")
    def _analysis_needs_token(self) -> "Settings":
        if self.analysis_grpc_target and self.analysis_internal_token is None:
            raise ValueError("ANALYSIS_INTERNAL_TOKEN es obligatorio cuando se configura ANALYSIS_GRPC_TARGET.")
        return self


@lru_cache
def get_settings() -> Settings:
    """Devuelve la configuración del proceso (se lee una sola vez)."""
    return Settings()  # type: ignore[call-arg]
