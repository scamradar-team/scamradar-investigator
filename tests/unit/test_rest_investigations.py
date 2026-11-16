"""Entrada REST: autenticación del BFF, validación, errores e idempotencia."""

from typing import Any

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import BFF_AUTH, OWNER, make_settings
from tests.doubles import InMemoryBackend
from tests.fake_provider import ScriptedProvider

IDENTITY = {"subjectId": OWNER, "role": "USER", "correlationId": "12c9d710-8f18-42c8-9459-4b1a69cecc23", "authVersion": 1}


def body(**overrides: Any) -> dict[str, Any]:
    return {"caseId": "case_01", "idempotencyKey": "start-1", "identity": IDENTITY, **overrides}


def client(backend: InMemoryBackend | None = None) -> TestClient:
    gateways = backend.gateways() if backend else None
    # Puerto 1: el servidor MCP no es alcanzable, así el trabajo en segundo plano falla de forma controlada.
    return TestClient(create_app(make_settings(port=1), gateways=gateways, provider=ScriptedProvider([])))


def test_requires_bff_token() -> None:
    with client(InMemoryBackend()) as http:
        assert http.post("/v1/investigations", json=body()).status_code == 401
        response = http.post("/v1/investigations", json=body(), headers={"Authorization": "Bearer incorrecto"})
    assert response.json() == {"error": {"code": "UNAUTHENTICATED", "retryable": False}}


def test_accepts_with_202_and_is_idempotent_by_key() -> None:
    backend = InMemoryBackend()
    with client(backend) as http:
        first = http.post("/v1/investigations", json=body(), headers=BFF_AUTH)
        again = http.post("/v1/investigations", json=body(), headers=BFF_AUTH)
    assert first.status_code == again.status_code == 202
    assert first.json() | {"status": "PENDING"} == first.json()
    assert set(first.json()) == {"id", "caseId", "status", "attempt", "createdAt", "updatedAt", "failureCode", "report"}
    assert again.json()["id"] == first.json()["id"]
    assert len(backend.investigations) == 1


def test_unreachable_mcp_marks_investigation_failed_with_tool_unavailable() -> None:
    backend = InMemoryBackend()
    with client(backend) as http:
        created = http.post("/v1/investigations", json=body(), headers=BFF_AUTH).json()
    saved = backend.investigations[created["id"]]
    assert (saved.status, saved.failure_code, saved.report) == ("FAILED", "TOOL_UNAVAILABLE", None)


def test_maps_business_errors() -> None:
    backend = InMemoryBackend()
    backend.add_case("case_02", OWNER, "otra oferta")
    with client(backend) as http:
        post = lambda payload, path="/v1/investigations": http.post(path, json=payload, headers=BFF_AUTH)  # noqa: E731
        assert post(body(caseId="no_existe")).status_code == 404
        assert post(body(identity={**IDENTITY, "subjectId": "otro"})).json()["error"]["code"] == "NOT_FOUND"
        assert post(body(caseId="../x")).json() == {"error": {"code": "BAD_USER_INPUT", "retryable": False}}
        assert post(body(userId="intruso")).status_code == 400
        assert post(body(identity={**IDENTITY, "authVersion": 2})).status_code == 400
        created = post(body()).json()
        assert post(body(caseId="case_02")).status_code == 409  # misma clave, otro caso
        retry = {"idempotencyKey": "retry-1", "identity": IDENTITY}
        assert post(retry, "/v1/investigations/no_existe/retry").status_code == 404
    assert created["status"] == "PENDING"


def test_retry_only_from_failed_and_increments_attempt() -> None:
    backend = InMemoryBackend()
    with client(backend) as http:
        created = http.post("/v1/investigations", json=body(), headers=BFF_AUTH).json()
    retry = {"idempotencyKey": "retry-1", "identity": IDENTITY}
    with client(backend) as http:
        path = f"/v1/investigations/{created['id']}/retry"
        retried = http.post(path, json=retry, headers=BFF_AUTH)
        repeated = http.post(path, json=retry, headers=BFF_AUTH)
        other = http.post(path, json={**retry, "identity": {**IDENTITY, "subjectId": "otro"}}, headers=BFF_AUTH)
    assert (retried.status_code, retried.json()["attempt"], retried.json()["status"]) == (202, 2, "PENDING")
    assert repeated.json()["attempt"] == 2 and other.status_code == 404


def test_without_persistence_responds_503_instead_of_keeping_state_in_memory() -> None:
    with client() as http:
        response = http.post("/v1/investigations", json=body(), headers=BFF_AUTH)
    assert response.status_code == 503
    assert response.json() == {"error": {"code": "SERVICE_UNAVAILABLE", "retryable": True}}
