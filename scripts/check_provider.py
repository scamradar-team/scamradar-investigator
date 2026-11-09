"""Comprobación controlada con el proveedor real (no se ejecuta en las pruebas automáticas).

Uso: python -m scripts.check_provider
Lee ANTHROPIC_API_KEY y ANTHROPIC_MODEL del entorno o de .env. Solo consulta el modelo;
no genera texto, por lo que no consume tokens de salida.
"""

import asyncio
import sys

from app.agent.provider import AnthropicProvider
from app.config import get_settings


async def main() -> int:
    settings = get_settings()
    key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
    status = await AnthropicProvider(key, settings.anthropic_model, settings.provider_timeout_seconds).check()
    print(f"Proveedor: {status.state} | modelo: {status.model} | {status.detail}")
    return 0 if status.ready else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
