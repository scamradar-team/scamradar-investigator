"""Persistencia de investigaciones como trabajos de scamradar-analysis (`*InvestigationJob`)."""

import grpc

from app.grpc_clients.connection import CONFLICT_CODES, NOT_FOUND_CODES, GrpcConnection, describe, status_of
from app.grpc_clients.generated import cases_pb2, cases_pb2_grpc
from app.grpc_clients.mapping import UnexpectedResponseError, can_retry, job_payload, report_json, to_investigation
from app.identity import IdentityContext
from app.investigations.gateway import (
    InvestigationConflictError,
    InvestigationNotFoundError,
    PersistenceUnavailableError,
)
from app.investigations.models import FailureCode, Investigation, InvestigationReport, InvestigationStatus

SERVICE = "scamradar-analysis"


class AnalysisInvestigationGateway:
    """Implementa `InvestigationGateway` sobre los trabajos de analysis.

    - analysis valida que el caso sea del usuario y aplica la idempotencia por clave y caso.
    - Reintento: analysis no tiene una operación aparte; `StartInvestigationJob` vuelve a tomar un
      trabajo FAILED mientras queden intentos (`max_attempts`) y suma `attempt_count`.
    - Pendiente en analysis: fechas del trabajo (ver docs/persistencia-investigaciones.md).
    """

    def __init__(self, connection: GrpcConnection) -> None:
        self._connection = connection

    async def create(self, case_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        request = cases_pb2.CreateInvestigationJobRequest(
            idempotency_key=idempotency_key, request_payload_json=job_payload(), case_id=case_id
        )
        investigation = self._map(await self._call("CreateInvestigationJob", request, identity))
        return investigation, investigation.status == InvestigationStatus.PENDING

    async def retry(self, investigation_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        job = await self._call("GetInvestigationJob", cases_pb2.InvestigationJobRequest(job_id=investigation_id), identity)
        current = self._map(job)
        if not can_retry(job):
            raise InvestigationConflictError("Solo se reintenta una investigación fallida con intentos disponibles.")
        # El trabajo queda listo para el siguiente intento; analysis lo pasa a RUNNING al tomarlo.
        upcoming = current.model_copy(
            update={"status": InvestigationStatus.PENDING, "attempt": job.attempt_count + 1, "failure_code": None}
        )
        return upcoming, True

    async def mark_running(self, investigation_id: str, identity: IdentityContext) -> None:
        await self._call("StartInvestigationJob", cases_pb2.InvestigationJobRequest(job_id=investigation_id), identity)

    async def complete(self, investigation_id: str, identity: IdentityContext, report: InvestigationReport) -> None:
        request = cases_pb2.CompleteInvestigationJobRequest(
            job_id=investigation_id,
            result_json=report_json(report),
            evidence_references=[evidence.evidence_id for evidence in report.evidence],
        )
        await self._call("CompleteInvestigationJob", request, identity)

    async def fail(self, investigation_id: str, identity: IdentityContext, code: FailureCode) -> None:
        request = cases_pb2.InvestigationJobRequest(job_id=investigation_id, failure_code=code.value)
        await self._call("FailInvestigationJob", request, identity)

    async def _call(self, method: str, request: object, identity: IdentityContext) -> cases_pb2.InvestigationJob:
        stub = cases_pb2_grpc.CasesStub(self._connection.channel)
        try:
            return await getattr(stub, method)(request, metadata=self._connection.metadata(identity), timeout=self._connection.timeout)
        except grpc.aio.AioRpcError as error:
            code = status_of(error)
            if code in NOT_FOUND_CODES:
                raise InvestigationNotFoundError(method) from error
            if code in CONFLICT_CODES:
                raise InvestigationConflictError(method) from error
            raise PersistenceUnavailableError(describe(SERVICE, error)) from error

    @staticmethod
    def _map(job: cases_pb2.InvestigationJob) -> Investigation:
        try:
            return to_investigation(job)
        except UnexpectedResponseError as exc:
            # Un trabajo que no es una investigación (u otro formato) se trata como inexistente.
            raise InvestigationNotFoundError(job.id) from exc
