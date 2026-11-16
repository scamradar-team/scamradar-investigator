"""Recorrido completo con uvicorn real: REST 202 → agente → MCP por HTTP → informe persistido."""

import asyncio
from typing import Any

import httpx2
import pytest

from app.investigations.models import Investigation
from tests.conftest import BFF_AUTH, OWNER, LiveServer
from tests.fake_provider import unavailable

pytestmark = pytest.mark.anyio

IDENTITY = {"subjectId": OWNER, "role": "USER", "correlationId": "12c9d710-8f18-42c8-9459-4b1a69cecc23", "authVersion": 1}


async def post(server: LiveServer, path: str, payload: dict[str, Any]) -> httpx2.Response:
    async with httpx2.AsyncClient(base_url=server.url, headers=BFF_AUTH) as http:
        return await http.post(path, json=payload)


async def wait_finished(server: LiveServer, investigation_id: str) -> Investigation:
    for _ in range(100):
        current = server.backend.investigations[investigation_id]
        if current.status in ("COMPLETED", "FAILED"):
            return current
        await asyncio.sleep(0.05)
    raise AssertionError("La investigación no terminó a tiempo.")


async def test_rest_request_produces_persisted_report_using_real_mcp(live_server: LiveServer) -> None:
    live_server.backend.add_case("case_flow", OWNER, "Paga un anticipo hoy mismo", "https://tienda.example.test/oferta")
    start = {"caseId": "case_flow", "idempotencyKey": "flow-1", "identity": IDENTITY}
    response = await post(live_server, "/v1/investigations", start)
    assert response.status_code == 202 and response.json()["status"] == "PENDING"

    finished = await wait_finished(live_server, response.json()["id"])
    assert finished.status == "COMPLETED" and finished.failure_code is None
    assert finished.report is not None
    # Solo el reporte validado se cita como antecedente; el pendiente no.
    assert [e.evidence_id for e in finished.report.evidence] == ["rep_ok"]
    offered = [t["name"] for t in live_server.provider.requests[-1]["tools"]]
    assert "save_investigation_report" not in offered

    repeated = await post(live_server, "/v1/investigations", start)
    assert repeated.json()["id"] == finished.id and repeated.json()["status"] == "COMPLETED"
    assert repeated.json()["report"]["evidence"][0]["evidenceId"] == "rep_ok"


async def test_provider_failure_is_recorded_and_explicit_retry_completes(live_server: LiveServer) -> None:
    live_server.backend.add_case("case_retry", OWNER, "Oferta sin enlace")
    live_server.provider.before_complete = unavailable
    try:
        created = (await post(live_server, "/v1/investigations", {"caseId": "case_retry", "idempotencyKey": "r-1", "identity": IDENTITY})).json()
        failed = await wait_finished(live_server, created["id"])
    finally:
        live_server.provider.before_complete = None
    assert (failed.status, failed.failure_code, failed.report) == ("FAILED", "PROVIDER_UNAVAILABLE", None)

    retried = await post(live_server, f"/v1/investigations/{created['id']}/retry", {"idempotencyKey": "r-2", "identity": IDENTITY})
    assert retried.status_code == 202 and retried.json()["attempt"] == 2
    finished = await wait_finished(live_server, created["id"])
    assert finished.status == "COMPLETED" and finished.report is not None
    assert finished.report.evidence == []  # sin análisis ni enlace: no se inventan evidencias


async def test_one_active_investigation_per_case(live_server: LiveServer) -> None:
    live_server.backend.add_case("case_busy", OWNER, "Oferta")
    gate = asyncio.Event()
    live_server.provider.before_complete = gate.wait
    try:
        first = await post(live_server, "/v1/investigations", {"caseId": "case_busy", "idempotencyKey": "b-1", "identity": IDENTITY})
        second = await post(live_server, "/v1/investigations", {"caseId": "case_busy", "idempotencyKey": "b-2", "identity": IDENTITY})
    finally:
        live_server.provider.before_complete = None
        gate.set()
    assert second.status_code == 409 and second.json()["error"]["code"] == "CONFLICT"
    await wait_finished(live_server, first.json()["id"])
