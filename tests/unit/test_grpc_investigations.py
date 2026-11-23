"""Persistencia de investigaciones como trabajos de analysis, sobre gRPC real de prueba."""

import json

import pytest

from app.grpc_clients.analysis_cases import AnalysisCasesClient
from app.grpc_clients.analysis_investigations import AnalysisInvestigationGateway
from app.grpc_clients.connection import GrpcConnection
from app.investigations.gateway import InvestigationConflictError, InvestigationNotFoundError, PersistenceUnavailableError
from app.investigations.models import FailureCode, InvestigationReport, InvestigationStatus
from tests.conftest import GrpcBackends
from tests.doubles import OTHER, OWNER, identity_for
from tests.grpc_fakes import ANALYSIS_TOKEN

pytestmark = pytest.mark.anyio

REPORT = InvestigationReport.model_validate({
    "summary": "Hay una señal; no prueba fraude.",
    "evidence": [{"source": "analysis", "evidenceId": "ev-1", "description": "Pide un código."}],
    "contradictions": [], "missingInformation": ["Identidad del vendedor."], "recommendedChecks": ["Canal oficial."],
})


def gateway(backends: GrpcBackends, timeout: float = 2.0) -> AnalysisInvestigationGateway:
    connection = GrpcConnection(backends.target, timeout, ANALYSIS_TOKEN)
    return AnalysisInvestigationGateway(connection, AnalysisCasesClient(connection))


async def test_create_is_idempotent_by_key_and_case(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    first, pending = await gateway(grpc_backends).create(case_id, identity_for(), "k-idem")
    again, _ = await gateway(grpc_backends).create(case_id, identity_for(), "k-idem")
    assert pending and first.status == InvestigationStatus.PENDING and first.attempt == 1
    assert (again.id, again.case_id) == (first.id, case_id)
    stored = json.loads(grpc_backends.cases.jobs[first.id]["payload"])
    assert stored == {"caseId": case_id, "kind": "investigation"}


async def test_same_key_with_other_case_conflicts(grpc_backends: GrpcBackends) -> None:
    first_case = grpc_backends.cases.add_case(OWNER, "a")
    second_case = grpc_backends.cases.add_case(OWNER, "b")
    await gateway(grpc_backends).create(first_case, identity_for(), "k-reuse")
    with pytest.raises(InvestigationConflictError):
        await gateway(grpc_backends).create(second_case, identity_for(), "k-reuse")


async def test_cannot_investigate_case_of_other_user(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    with pytest.raises(InvestigationNotFoundError):
        await gateway(grpc_backends).create(case_id, identity_for(OTHER), "k-other")
    assert not any(job["owner"] == OTHER for job in grpc_backends.cases.jobs.values())


async def test_full_lifecycle_stores_report_and_evidence_references(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    gw = gateway(grpc_backends)
    job, _ = await gw.create(case_id, identity_for(), "k-life")
    await gw.mark_running(job.id, identity_for())
    with pytest.raises(InvestigationConflictError):
        await gw.mark_running(job.id, identity_for())  # otra ejecución no puede tomarlo
    await gw.complete(job.id, identity_for(), REPORT)
    await gw.complete(job.id, identity_for(), REPORT)  # repetir no duplica ni falla
    stored = grpc_backends.cases.jobs[job.id]
    assert stored["status"] == "COMPLETED" and stored["refs"] == ["ev-1"]
    finished, pending = await gw.create(case_id, identity_for(), "k-life")
    assert not pending and finished.report == REPORT and finished.failure_code is None


async def test_fail_and_retry_rules(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    gw = gateway(grpc_backends)
    job, _ = await gw.create(case_id, identity_for(), "k-fail")
    with pytest.raises(InvestigationConflictError):
        await gw.retry(job.id, identity_for(), "r-1")  # solo desde FAILED
    await gw.fail(job.id, identity_for(), FailureCode.PROVIDER_UNAVAILABLE)
    failed, pending = await gw.create(case_id, identity_for(), "k-fail")
    assert (failed.status, failed.failure_code, pending) == (InvestigationStatus.FAILED, FailureCode.INTERNAL_ERROR, False)
    with pytest.raises(PersistenceUnavailableError, match="reintentar"):
        await gw.retry(job.id, identity_for(), "r-2")
    with pytest.raises(InvestigationNotFoundError):
        await gw.retry(job.id, identity_for(OTHER), "r-3")


async def test_jobs_that_are_not_investigations_are_hidden(grpc_backends: GrpcBackends) -> None:
    gw = gateway(grpc_backends)
    foreign = {"id": "job-ajeno", "owner": OWNER, "key": "x", "hash": "h", "payload": '{"kind":"mcp-analysis"}',
               "status": "FAILED", "result": "", "refs": []}
    grpc_backends.cases.jobs["job-ajeno"] = foreign
    with pytest.raises(InvestigationNotFoundError):
        await gw.retry("job-ajeno", identity_for(), "r-x")


async def test_unreachable_analysis_is_persistence_unavailable() -> None:
    connection = GrpcConnection("127.0.0.1:1", 0.5, ANALYSIS_TOKEN)
    gw = AnalysisInvestigationGateway(connection, AnalysisCasesClient(connection))
    with pytest.raises(PersistenceUnavailableError):
        await gw.create("c", identity_for(), "k")
    with pytest.raises(PersistenceUnavailableError):
        await gw.mark_running("j", identity_for())
