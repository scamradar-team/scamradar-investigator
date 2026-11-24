"""Recorrido con los clientes gRPC reales: REST → agente → MCP por HTTP → gRPC (analysis/reports).

La app se arma solo con la configuración (sin dobles inyectados), como en producción. analysis y
reports son servidores gRPC de prueba (tests/grpc_fakes); el modelo es el proveedor simulado.
"""

import asyncio
import json
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass

import httpx2
import pytest
import uvicorn

from app.grpc_clients.generated import reports_pb2
from app.main import create_app
from tests.conftest import BFF_AUTH, GrpcBackends, free_port, make_settings
from tests.doubles import OWNER
from tests.fake_provider import PolicyProvider, unavailable
from tests.grpc_fakes import ANALYSIS_TOKEN

pytestmark = pytest.mark.anyio
IDENTITY = {"subjectId": OWNER, "role": "USER", "correlationId": "12c9d710-8f18-42c8-9459-4b1a69cecc23", "authVersion": 1}


@dataclass
class GrpcApp:
    url: str
    provider: PolicyProvider


@pytest.fixture(scope="module")
def grpc_app(grpc_backends: GrpcBackends) -> Iterator[GrpcApp]:
    port = free_port()
    settings = make_settings(port, analysis_grpc_target=grpc_backends.target, analysis_internal_token=ANALYSIS_TOKEN,
                             reports_grpc_target=grpc_backends.target)
    provider = PolicyProvider()
    server = uvicorn.Server(uvicorn.Config(create_app(settings, provider=provider), port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield GrpcApp(f"http://127.0.0.1:{port}", provider)
    server.should_exit = True
    thread.join(timeout=5)


async def wait_status(backends: GrpcBackends, job_id: str) -> dict:
    for _ in range(100):
        job = backends.cases.jobs[job_id]
        if job["status"] in ("COMPLETED", "FAILED"):
            return job
        await asyncio.sleep(0.05)
    raise AssertionError("La investigación no terminó a tiempo.")


async def test_report_is_built_from_grpc_data_and_saved_in_analysis(grpc_app: GrpcApp, grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Envía el código del SMS", "https://estafa-ejemplo.cl/promo", "estafa-ejemplo.cl")
    grpc_backends.reports.add("estafa-ejemplo.cl", "rep-validado", reports_pb2.VALIDATED)
    grpc_backends.reports.add("estafa-ejemplo.cl", "rep-pendiente", reports_pb2.PENDING)
    async with httpx2.AsyncClient(base_url=grpc_app.url, headers=BFF_AUTH) as http:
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


async def test_case_of_other_user_is_rejected_before_creating_a_job(grpc_app: GrpcApp, grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case("11111111-2222-4333-8444-555555555555", "Caso ajeno")
    jobs_before = len(grpc_backends.cases.jobs)
    async with httpx2.AsyncClient(base_url=grpc_app.url, headers=BFF_AUTH) as http:
        response = await http.post("/v1/investigations", json={"caseId": case_id, "idempotencyKey": "ajeno", "identity": IDENTITY})
    assert response.status_code == 404 and len(grpc_backends.cases.jobs) == jobs_before


async def test_provider_failure_is_saved_in_analysis_and_retry_completes_same_job(
    grpc_app: GrpcApp, grpc_backends: GrpcBackends
) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Oferta sin enlace")
    grpc_app.provider.before_complete = unavailable
    try:
        async with httpx2.AsyncClient(base_url=grpc_app.url, headers=BFF_AUTH) as http:
            accepted = (await http.post("/v1/investigations", json={"caseId": case_id, "idempotencyKey": "reintento-grpc", "identity": IDENTITY})).json()
            failed = await wait_status(grpc_backends, accepted["id"])
    finally:
        grpc_app.provider.before_complete = None
    assert (failed["status"], failed["failure"], failed["attempts"]) == ("FAILED", "PROVIDER_UNAVAILABLE", 1)

    async with httpx2.AsyncClient(base_url=grpc_app.url, headers=BFF_AUTH) as http:
        retried = await http.post(f"/v1/investigations/{accepted['id']}/retry", json={"idempotencyKey": "r-grpc", "identity": IDENTITY})
        assert retried.status_code == 202
        assert (retried.json()["id"], retried.json()["status"], retried.json()["attempt"]) == (accepted["id"], "PENDING", 2)
        for _ in range(100):
            if grpc_backends.cases.jobs[accepted["id"]]["status"] == "COMPLETED":
                break
            await asyncio.sleep(0.05)
        repeated = await http.post("/v1/investigations", json={"caseId": case_id, "idempotencyKey": "reintento-grpc", "identity": IDENTITY})
    job = grpc_backends.cases.jobs[accepted["id"]]
    assert (job["status"], job["attempts"], job["failure"]) == ("COMPLETED", 2, "")
    assert (repeated.json()["status"], repeated.json()["attempt"], repeated.json()["failureCode"]) == ("COMPLETED", 2, None)


async def test_health_lists_tools_and_retry_of_unknown_job_is_not_found(grpc_app: GrpcApp, grpc_backends: GrpcBackends) -> None:
    async with httpx2.AsyncClient(base_url=grpc_app.url, headers=BFF_AUTH) as http:
        health = (await http.get("/health/dependencies")).json()
        missing = await http.post("/v1/investigations/no-existe/retry", json={"idempotencyKey": "r", "identity": IDENTITY})
    assert "get_case" in health["mcp_tools"] and health["mcp_error"] is None
    assert missing.status_code == 404
