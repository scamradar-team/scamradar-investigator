"""Comprobación controlada con el proveedor real (no se ejecuta en las pruebas automáticas).

Uso: python -m scripts.check_provider
Lee el proveedor, la clave y el modelo del entorno o de .env. Solo consulta el modelo;
no genera texto, por lo que no consume tokens de salida.
"""

import asyncio
import secrets
import sys

from pydantic import ValidationError
from app.agent.provider_factory import build_provider
from app.config import Settings


async def main() -> int:
    try:
        settings = Settings(mcp_internal_token=secrets.token_urlsafe(32),
                            bff_internal_token=secrets.token_urlsafe(32))
    except ValidationError:
        print("La configuración del proveedor no es válida; revise el modelo y los límites.")
        return 1
    provider = None
    try:
        provider = build_provider(settings)
        async with asyncio.timeout(45):
            status = await provider.check()
    except TimeoutError:
        print("La comprobación del proveedor superó el plazo de 45 segundos.")
        return 1
    except Exception:
        print("No se pudo completar la comprobación del proveedor.")
        return 1
    finally:
        close = getattr(provider, "aclose", None)
        if close:
            try:
                await close()
            except Exception:
                print("No se pudo cerrar la conexión del proveedor.")
                return 1
    print(f"Proveedor: {settings.llm_provider} | estado: {status.state} | modelo: {status.model} | {status.detail}")
    return 0 if status.ready else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
