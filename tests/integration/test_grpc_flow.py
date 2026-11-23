"""Recorrido con los clientes gRPC reales: REST → agente → MCP por HTTP → gRPC (analysis/reports).

La app se arma solo con la configuración (sin dobles inyectados), como en producción. analysis y
reports son servidores gRPC de prueba (tests/grpc_fakes); el modelo es el proveedor simulado.
"""

import asyncio
import json
import threading
import time
from collections.abc import Iterator

import httpx2
import pytest
import uvicorn

from app.grpc_clients.generated import reports_pb2
from app.main import create_app
from tests.conftest import BFF_AUTH, GrpcBackends, free_port, make_settings
from tests.doubles import OWNER
from tests.fake_provider import PolicyProvider
from tests.grpc_fakes import ANALYSIS_TOKEN

pytestmark = pytest.mark.anyio
IDENTITY = {"subjectId": OWNER, "role": "USER", "correlationId": "12c9d710-8f18-42c8-9459-4b1a69cecc23", "authVersion": 1}


@pytest.fixture(scope="module")
def grpc_app(grpc_backends: GrpcBackends) -> Iterator[str]:
    port = free_port()
    settings = make_settings(port, analysis_grpc_target=grpc_backends.target, analysis_internal_token=ANALYSIS_TOKEN,
                             reports_grpc_target=grpc_backends.target)
    server = uvicorn.Server(uvicorn.Config(create_app(settings, provider=PolicyProvider()), port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


async def wait_status(backends: GrpcBackends, job_id: str) -> dict:
    for _ in range(100):
        job = backends.cases.jobs[job_id]
        if job["status"] in ("COMPLETED", "FAILED"):
            return job
        await asyncio.sleep(0.05)
    raise AssertionError("La investigación no terminó a tiempo.")


async def test_report_is_built_from_grpc_data_and_saved_in_analysis(grpc_app: str, grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Envía el código del SMS", "https://estafa-ejemplo.cl/promo", "estafa-ejemplo.cl")
    grpc_backends.reports.add("estafa-ejemplo.cl", "rep-validado", reports_pb2.VALIDATED)
    grpc_backends.reports.add("estafa-ejemplo.cl", "rep-pendiente", reports_pb2.PENDING)
    async with httpx2.AsyncClient(base_url=grpc_app, headers=BFF_AUTH) as http:
        accepted = await http.post("/v1/investigations", json={"caseId": case_id, "idempotencyKey": "flujo-grpc", "identity": IDENTITY})
        assert accepted.status_code == 202 and accepted.json()["status"] == "PENDING"
        job = await wait_status(grpc_backends, accepted.json()["id"])
        assert job["status"] == "COMPLETED"
        report = json.loads(job["result"])
        cited = [e["evidenceId"] for e in report["evidence"]]
        assert cited == [f"ev-{case_id[:8]}", "rep-validado"]  # evidencia de analysis + reporte validado; no el pendiente
        assert job["refs"] == cited

        repeated = await http.post("/v1/investigations", json={"caseId": case_id, "idempotencyKey": "flujo-grpc", "identity": IDENTITY})
    assert repeated.json()["status"] == "COMPLETED" and repeated.json()["report"]["evidence"][1]["evidenceId"] == "rep-validado"


async def test_case_of_other_user_is_rejected_before_creating_a_job(grpc_app: str, grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case("11111111-2222-4333-8444-555555555555", "Caso ajeno")
    jobs_before = len(grpc_backends.cases.jobs)
    async with httpx2.AsyncClient(base_url=grpc_app, headers=BFF_AUTH) as http:
        response = await http.post("/v1/investigations", json={"caseId": case_id, "idempotencyKey": "ajeno", "identity": IDENTITY})
    assert response.status_code == 404 and len(grpc_backends.cases.jobs) == jobs_before


async def test_health_lists_tools_and_retry_is_not_supported_yet(grpc_app: str, grpc_backends: GrpcBackends) -> None:
    async with httpx2.AsyncClient(base_url=grpc_app, headers=BFF_AUTH) as http:
        health = (await http.get("/health/dependencies")).json()
        missing = await http.post("/v1/investigations/no-existe/retry", json={"idempotencyKey": "r", "identity": IDENTITY})
    assert "get_case" in health["mcp_tools"] and health["mcp_error"] is None
    assert missing.status_code == 404
