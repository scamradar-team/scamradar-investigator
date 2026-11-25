"""Persistencia de investigaciones como trabajos de analysis, sobre gRPC real de prueba."""

import json

import pytest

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
ME = identity_for()


def gateway(backends: GrpcBackends, timeout: float = 2.0) -> AnalysisInvestigationGateway:
    return AnalysisInvestigationGateway(GrpcConnection(backends.target, timeout, ANALYSIS_TOKEN))


async def test_create_sends_case_and_is_idempotent(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    first, pending = await gateway(grpc_backends).create(case_id, ME, "k-idem")
    again, _ = await gateway(grpc_backends).create(case_id, ME, "k-idem")
    assert pending and (first.status, first.attempt, first.case_id) == (InvestigationStatus.PENDING, 1, case_id)
    assert again.id == first.id
    stored = grpc_backends.cases.jobs[first.id]
    assert (stored["case_id"], json.loads(stored["payload"])) == (case_id, {"kind": "investigation"})


async def test_same_key_with_other_case_conflicts(grpc_backends: GrpcBackends) -> None:
    first_case = grpc_backends.cases.add_case(OWNER, "a")
    second_case = grpc_backends.cases.add_case(OWNER, "b")
    await gateway(grpc_backends).create(first_case, ME, "k-reuse")
    with pytest.raises(InvestigationConflictError):
        await gateway(grpc_backends).create(second_case, ME, "k-reuse")


async def test_case_of_other_user_is_rejected_by_analysis(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    with pytest.raises(InvestigationNotFoundError):
        await gateway(grpc_backends).create(case_id, identity_for(OTHER), "k-other")
    assert not any(job["owner"] == OTHER for job in grpc_backends.cases.jobs.values())


async def test_full_lifecycle_stores_report_and_evidence_references(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    gw = gateway(grpc_backends)
    job, _ = await gw.create(case_id, ME, "k-life")
    await gw.mark_running(job.id, ME)
    with pytest.raises(InvestigationConflictError):
        await gw.mark_running(job.id, ME)  # otra ejecución no puede tomarlo
    await gw.complete(job.id, ME, REPORT)
    await gw.complete(job.id, ME, REPORT)  # repetir no duplica ni falla
    stored = grpc_backends.cases.jobs[job.id]
    assert stored["status"] == "COMPLETED" and stored["refs"] == ["ev-1"]
    finished, pending = await gw.create(case_id, ME, "k-life")
    assert not pending and finished.report == REPORT and finished.failure_code is None and finished.attempt == 1


async def test_failure_code_is_saved_and_retry_uses_next_attempt(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    gw = gateway(grpc_backends)
    job, _ = await gw.create(case_id, ME, "k-fail")
    with pytest.raises(InvestigationConflictError):
        await gw.retry(job.id, ME, "r-0")  # solo desde FAILED
    await gw.mark_running(job.id, ME)
    await gw.fail(job.id, ME, FailureCode.PROVIDER_UNAVAILABLE)
    failed, pending = await gw.create(case_id, ME, "k-fail")
    assert (failed.status, failed.failure_code, failed.attempt, pending) == (
        InvestigationStatus.FAILED, FailureCode.PROVIDER_UNAVAILABLE, 1, False)

    upcoming, schedule = await gw.retry(job.id, ME, "r-1")
    assert schedule and (upcoming.id, upcoming.status, upcoming.attempt, upcoming.failure_code) == (
        job.id, InvestigationStatus.PENDING, 2, None)
    await gw.mark_running(job.id, ME)  # analysis toma el PENDING aceptado por Retry
    assert grpc_backends.cases.jobs[job.id]["attempts"] == 2
    with pytest.raises(InvestigationNotFoundError):
        await gw.retry(job.id, identity_for(OTHER), "r-2")


async def test_retry_is_rejected_when_attempts_are_exhausted(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "x")
    gw = gateway(grpc_backends)
    job, _ = await gw.create(case_id, ME, "k-max")
    for attempt in range(3):
        if attempt:
            await gw.retry(job.id, ME, f"retry-{attempt}")
        await gw.mark_running(job.id, ME)
        await gw.fail(job.id, ME, FailureCode.TIME_LIMIT_EXCEEDED)
    with pytest.raises(InvestigationConflictError):
        await gw.retry(job.id, ME, "r-max")


async def test_jobs_that_are_not_investigations_are_hidden(grpc_backends: GrpcBackends) -> None:
    grpc_backends.cases.jobs["job-ajeno"] = {"id": "job-ajeno", "owner": OWNER, "key": "x", "hash": "h",
                                             "payload": '{"kind":"mcp-analysis"}', "status": "FAILED", "result": "", "refs": []}
    with pytest.raises(InvestigationNotFoundError):
        await gateway(grpc_backends).retry("job-ajeno", ME, "r-x")


async def test_unreachable_analysis_is_persistence_unavailable() -> None:
    gw = AnalysisInvestigationGateway(GrpcConnection("127.0.0.1:1", 0.5, ANALYSIS_TOKEN))
    with pytest.raises(PersistenceUnavailableError):
        await gw.create("c", ME, "k")
    with pytest.raises(PersistenceUnavailableError):
        await gw.mark_running("j", ME)


async def test_retry_replays_completed_work_and_preserves_persisted_dates(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Oferta")
    gw = gateway(grpc_backends)
    job, _ = await gw.create(case_id, ME, "stable-dates")
    await gw.mark_running(job.id, ME)
    await gw.fail(job.id, ME, FailureCode.PROVIDER_UNAVAILABLE)
    await gw.retry(job.id, ME, "stable-retry")
    await gw.mark_running(job.id, ME)
    await gw.complete(job.id, ME, REPORT)
    first, schedule = await gw.retry(job.id, ME, "stable-retry")
    repeated, _ = await gw.retry(job.id, ME, "stable-retry")
    assert not schedule and first.status == InvestigationStatus.COMPLETED
    assert first.created_at == job.created_at == repeated.created_at
    assert first.updated_at == repeated.updated_at and first.report == REPORT


async def test_missing_persisted_dates_are_rejected_instead_of_invented(grpc_backends: GrpcBackends) -> None:
    case_id = grpc_backends.cases.add_case(OWNER, "Oferta")
    gw = gateway(grpc_backends)
    job, _ = await gw.create(case_id, ME, "missing-dates")
    grpc_backends.cases.jobs[job.id]["created_at"] = ""
    with pytest.raises(InvestigationNotFoundError):
        await gw.create(case_id, ME, "missing-dates")
