"""Comprobación controlada del agente con el proveedor REAL y datos de ejemplo en memoria.

Uso (desde la raíz del repositorio, con ANTHROPIC_API_KEY en .env):  python -m scripts.demo_investigation

Levanta la aplicación en un puerto local, usa los dobles de `tests/doubles.py` en lugar de analysis
y reports, y ejecuta una investigación de punta a punta (REST → agente → MCP por HTTP). Consume
tokens del proveedor. No demuestra la integración con analysis ni reports.
"""

import asyncio
import json
import sys
import uuid

import httpx2
import uvicorn

from app.agent.provider import AnthropicProvider
from app.config import get_settings
from app.main import create_app
from tests.conftest import free_port
from tests.doubles import OWNER, InMemoryBackend

IDENTITY = {"subjectId": OWNER, "role": "USER", "correlationId": str(uuid.uuid4()), "authVersion": 1}


async def main() -> int:
    base = get_settings()
    if base.anthropic_api_key is None:
        print("Falta ANTHROPIC_API_KEY en el entorno o en .env.")
        return 1
    port = free_port()
    settings = base.model_copy(update={"mcp_server_url": f"http://127.0.0.1:{port}/mcp/"})
    backend = InMemoryBackend()
    provider = AnthropicProvider(base.anthropic_api_key.get_secret_value(), base.anthropic_model, base.provider_timeout_seconds)
    server = uvicorn.Server(uvicorn.Config(create_app(settings, backend.gateways(), provider), port=port, log_level="warning"))
    serving = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.05)

    headers = {"Authorization": f"Bearer {base.bff_internal_token.get_secret_value()}"}
    async with httpx2.AsyncClient(base_url=f"http://127.0.0.1:{port}", headers=headers) as http:
        body = {"caseId": "case_01", "idempotencyKey": "demo-1", "identity": IDENTITY}
        accepted = (await http.post("/v1/investigations", json=body)).json()
    print(f"Aceptada: {accepted['id']} ({accepted['status']}). Modelo: {provider.model}. Esperando al agente…")

    while backend.investigations[accepted["id"]].status in ("PENDING", "RUNNING"):
        await asyncio.sleep(0.5)
    result = backend.investigations[accepted["id"]]
    print(json.dumps(result.model_dump(by_alias=True), ensure_ascii=False, indent=2))
    server.should_exit = True
    await serving
    return 0 if result.status == "COMPLETED" else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
