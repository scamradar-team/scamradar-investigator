"""Prueba controlada del proveedor real contra backend simulado en memoria.

Desde scamradar-investigator/: python -m scripts.demo_investigation
Consume tokens. Valida el agente y el transporte MCP local, no analysis ni reports reales.
"""

import asyncio
import json
import secrets
import sys
import uuid

import httpx2
import uvicorn

from app.agent.provider_factory import build_provider
from app.agent.provider_types import LlmProvider
from app.config import Settings
from app.main import create_app
from tests.conftest import free_port
from tests.doubles import OWNER, InMemoryBackend

START_TIMEOUT_SECONDS = 10
REQUEST_TIMEOUT_SECONDS = 10
INVESTIGATION_TIMEOUT_SECONDS = 75
TOTAL_TIMEOUT_SECONDS = 100
SHUTDOWN_TIMEOUT_SECONDS = 5
IDENTITY = {"subjectId": OWNER, "role": "USER", "correlationId": str(uuid.uuid4()), "authVersion": 1}


def _load_settings() -> Settings:
    """Carga la clave/modelo del entorno o .env con credenciales internas efímeras."""
    return Settings(mcp_internal_token=secrets.token_urlsafe(32), bff_internal_token=secrets.token_urlsafe(32))


async def _wait_until_started(server: uvicorn.Server, serving: asyncio.Task[bool]) -> None:
    async with asyncio.timeout(START_TIMEOUT_SECONDS):
        while not server.started:
            if serving.done():
                await serving
                raise RuntimeError("El servidor local terminó antes de iniciar.")
            await asyncio.sleep(0.05)


async def _wait_for_result(backend: InMemoryBackend, investigation_id: str):
    async with asyncio.timeout(INVESTIGATION_TIMEOUT_SECONDS):
        while backend.investigations[investigation_id].status in ("PENDING", "RUNNING"):
            await asyncio.sleep(0.25)
    return backend.investigations[investigation_id]


async def _stop_server(server: uvicorn.Server, serving: asyncio.Task[bool]) -> None:
    server.should_exit = True
    try:
        await asyncio.wait_for(asyncio.shield(serving), timeout=SHUTDOWN_TIMEOUT_SECONDS)
    except TimeoutError:
        serving.cancel()
        try:
            await serving
        except asyncio.CancelledError:
            pass
    except Exception:
        pass


def _print_summary(result, provider: LlmProvider) -> None:
    summary = {"estado": result.status, "modelo": provider.model, "investigacion": result.id}
    if result.status == "COMPLETED" and result.report is not None:
        summary["caso"] = result.case_id
        summary["datos"] = "simulados en memoria; evidencia sintética"
        summary["evidencia"] = [item.evidence_id for item in result.report.evidence]
    print(json.dumps(summary, ensure_ascii=False))


async def main() -> int:
    server = None
    serving = None
    try:
        base = _load_settings()
        key = base.gemini_api_key if base.llm_provider == "gemini" else base.anthropic_api_key
        if key is None:
            print("Falta la clave del proveedor seleccionado; revise el archivo privado de configuración.")
            return 1
        backend = InMemoryBackend()
        provider = build_provider(base)
        async with asyncio.timeout(TOTAL_TIMEOUT_SECONDS):
            port = free_port()
            settings = base.model_copy(update={"mcp_server_url": f"http://127.0.0.1:{port}/mcp/"})
            server = uvicorn.Server(uvicorn.Config(create_app(settings, backend.gateways(), provider), port=port, log_level="error"))
            serving = asyncio.create_task(server.serve())
            await _wait_until_started(server, serving)
            headers = {"Authorization": f"Bearer {base.bff_internal_token.get_secret_value()}"}
            async with httpx2.AsyncClient(base_url=f"http://127.0.0.1:{port}", headers=headers, timeout=REQUEST_TIMEOUT_SECONDS) as http:
                body = {"caseId": "case_01", "idempotencyKey": "demo-1", "identity": IDENTITY}
                response = await http.post("/v1/investigations", json=body)
                response.raise_for_status()
                accepted = response.json()
            result = await _wait_for_result(backend, accepted["id"])
            _print_summary(result, provider)
            return 0 if result.status == "COMPLETED" else 1
    except TimeoutError:
        print("La prueba superó uno de sus plazos configurados.")
        return 1
    except Exception:
        print("La prueba controlada no pudo completarse; revise la configuración y el servicio local.")
        return 1
    finally:
        if server is not None and serving is not None:
            await _stop_server(server, serving)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
