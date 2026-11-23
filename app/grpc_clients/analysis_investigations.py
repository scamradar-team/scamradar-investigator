"""Persistencia de investigaciones como trabajos de scamradar-analysis (`*InvestigationJob`)."""

import logging

import grpc

from app.grpc_clients.analysis_cases import AnalysisCasesClient
from app.grpc_clients.connection import CONFLICT_CODES, NOT_FOUND_CODES, GrpcConnection, describe, status_of
from app.grpc_clients.generated import cases_pb2, cases_pb2_grpc
from app.grpc_clients.mapping import UnexpectedResponseError, job_payload, report_json, to_investigation
from app.identity import IdentityContext
from app.investigations.gateway import (
    InvestigationConflictError,
    InvestigationNotFoundError,
    PersistenceUnavailableError,
)
from app.investigations.models import FailureCode, Investigation, InvestigationReport, InvestigationStatus
from app.mcp_server.gateways import CaseNotFoundError, GatewayUnavailableError

logger = logging.getLogger("scamradar.investigator.grpc")
SERVICE = "scamradar-analysis"


class AnalysisInvestigationGateway:
    """Implementa `InvestigationGateway` sobre los trabajos de analysis.

    - La idempotencia por clave la aplica analysis (misma clave y caso → mismo trabajo).
    - Antes de crear, verifica con `GetCase` que el caso sea del usuario.
    - analysis aún no admite reintentos ni guarda el código de fallo (ver docs/persistencia-investigaciones.md).
    """

    def __init__(self, connection: GrpcConnection, cases: AnalysisCasesClient) -> None:
        self._connection = connection
        self._cases = cases

    async def create(self, case_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        try:
            await self._cases.get_case(case_id, identity)
        except CaseNotFoundError as exc:
            raise InvestigationNotFoundError(case_id) from exc
        except GatewayUnavailableError as exc:
            raise PersistenceUnavailableError(str(exc)) from exc
        request = cases_pb2.CreateInvestigationJobRequest(idempotency_key=idempotency_key, request_payload_json=job_payload(case_id))
        investigation = self._map(await self._call("CreateInvestigationJob", request, identity))
        return investigation, investigation.status == InvestigationStatus.PENDING

    async def retry(self, investigation_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        job = self._map(await self._call("GetInvestigationJob", cases_pb2.InvestigationJobRequest(job_id=investigation_id), identity))
        if job.status != InvestigationStatus.FAILED:
            raise InvestigationConflictError("Solo se reintenta una investigación fallida.")
        raise PersistenceUnavailableError(f"{SERVICE} aún no permite reintentar investigaciones fallidas.")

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
        # analysis no recibe el código: queda solo en el registro del investigador.
        logger.info("Investigación %s marcada FAILED en analysis (código %s).", investigation_id, code.value)
        await self._call("FailInvestigationJob", cases_pb2.InvestigationJobRequest(job_id=investigation_id), identity)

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
