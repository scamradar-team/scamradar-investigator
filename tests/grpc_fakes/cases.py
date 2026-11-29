"""Servidor gRPC de prueba que imita las reglas de scamradar-analysis.

Corre sobre gRPC real (puerto local) para probar los clientes de punta a punta. Reproducen lo que
hace analysis en app/grpc/case_identity.py, interceptors.py y analysis/job_store.py: token interno,
identidad JSON con UUID, caso obligatorio y propio, idempotencia por cuenta+clave+payload+caso,
intentos (máximo 3), reintento desde FAILED y códigos de fallo del contrato.
"""

import hashlib
import json
import uuid
from uuid import UUID

import grpc

from app.grpc_clients.generated import cases_pb2, cases_pb2_grpc
from tests.grpc_fakes.case_history import list_cases_page
from tests.grpc_fakes.jobs import retry_job, job_message, now

ANALYSIS_TOKEN = "token-interno-analysis-de-prueba"
MAX_ATTEMPTS = 3
_FAILURE_CODES = {"PROVIDER_UNAVAILABLE", "TIME_LIMIT_EXCEEDED", "TOOL_UNAVAILABLE", "INTERNAL_ERROR"}
_KEYS = {"subjectId", "role", "correlationId", "authVersion"}


def _subject(context: grpc.ServicerContext) -> str:
    metadata = dict(context.invocation_metadata())
    if metadata.get("x-internal-token") != ANALYSIS_TOKEN:
        context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid internal token")
    try:
        identity = json.loads(metadata["x-scamradar-identity"])
        assert set(identity) == _KEYS and identity["authVersion"] == 1 and identity["role"] in {"USER", "ADMIN"}
        UUID(identity["subjectId"])
        UUID(identity["correlationId"])
        return identity["subjectId"]
    except (KeyError, ValueError, AssertionError, TypeError):
        context.abort(grpc.StatusCode.UNAUTHENTICATED, "La identidad interna no es válida.")
        raise


class FakeCases(cases_pb2_grpc.CasesServicer):
    """Casos, análisis y trabajos en memoria."""

    def __init__(self) -> None:
        self.cases: dict[str, tuple[str, cases_pb2.Case]] = {}
        self.analyses: dict[str, cases_pb2.Analysis] = {}
        self.jobs: dict[str, dict] = {}
        self.retries = {}

    def add_case(self, owner: str, text: str, url: str | None = None, domain: str | None = None, evidence: bool = True) -> str:
        case_id = str(uuid.uuid4())
        case = cases_pb2.Case(id=case_id, offer_text=text, declared_seller="Vendedor X", status=cases_pb2.COMPLETED,
                              created_at="2026-11-23T10:00:00Z", updated_at="2026-11-23T10:00:00Z")
        if url:
            case.offer_url, case.domain = url, domain or ""
        self.cases[case_id] = (owner, case)
        items = [cases_pb2.Evidence(id=f"ev-{case_id[:8]}", rule_id="credential_request",
                                    description="Solicita un código de verificación.", excerpt="envía el código")] if evidence else []
        rules = [cases_pb2.ActivatedRule(id="credential_request", version="1", description="Pide credenciales o códigos.",
                                         weight=40, evidence_ids=[i.id for i in items])] if evidence else []
        self.analyses[case_id] = cases_pb2.Analysis(id=f"an-{case_id[:8]}", case_id=case_id, score=40 if evidence else 0,
                                                    band=cases_pb2.MEDIUM if evidence else cases_pb2.LOW, rules_version="1.0.0",
                                                    activated_rules=rules, evidence=items)
        return case_id

    def _own_case(self, case_id: str, context: grpc.ServicerContext) -> str:
        subject = _subject(context)
        owner, _ = self.cases.get(case_id, (None, None))
        if owner != subject:
            context.abort(grpc.StatusCode.NOT_FOUND, "No se encontró el caso.")
        return subject

    def GetCase(self, request, context):
        self._own_case(request.case_id, context)
        return self.cases[request.case_id][1]

    def ListCases(self, request, context): return list_cases_page(self.cases, _subject(context), request, context)

    def GetAnalysis(self, request, context):
        self._own_case(request.case_id, context)
        analysis = self.analyses.get(request.case_id)
        return cases_pb2.AnalysisReply(found=analysis is not None, analysis=analysis)

    def CreateInvestigationJob(self, request, context):
        subject = _subject(context)
        if not request.case_id:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "A case ID is required for an investigation.")
        if self.cases.get(request.case_id, (None, None))[0] != subject:
            context.abort(grpc.StatusCode.NOT_FOUND, "Case was not found.")
        canonical = json.dumps([json.loads(request.request_payload_json or "{}"), request.case_id], sort_keys=True)
        digest = hashlib.sha256(canonical.encode()).hexdigest()
        for job in self.jobs.values():
            if job["owner"] == subject and job["key"] == request.idempotency_key:
                if job["hash"] != digest:
                    context.abort(grpc.StatusCode.ALREADY_EXISTS, "Idempotency key was reused with a different payload.")
                return self._message(job)
        if any(j.get("case_id") == request.case_id and j["status"] in {"PENDING", "RUNNING"} for j in self.jobs.values()):
            context.abort(grpc.StatusCode.ALREADY_EXISTS, "El caso ya tiene una investigación activa.")
        job = {"id": str(uuid.uuid4()), "owner": subject, "key": request.idempotency_key, "hash": digest,
               "payload": request.request_payload_json, "status": "PENDING", "result": "", "refs": [],
               "case_id": request.case_id, "attempts": 0, "failure": "", "created_at": now(), "updated_at": now()}
        self.jobs[job["id"]] = job
        return self._message(job)

    def GetInvestigationJob(self, request, context):
        return self._message(self._job(request.job_id, context))

    def RetryInvestigationJob(self, request, context):
        return retry_job(self, request, context)

    def StartInvestigationJob(self, request, context):
        job = self._job(request.job_id, context)
        if job["status"] != "PENDING" or job["attempts"] >= MAX_ATTEMPTS:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Only retryable jobs with attempts remaining can be claimed.")
        job.update(status="RUNNING", attempts=job["attempts"] + 1, failure="", updated_at=now())
        return self._message(job)

    def FailInvestigationJob(self, request, context):
        code = request.failure_code or "INTERNAL_ERROR"
        if code not in _FAILURE_CODES:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Failure code is not part of the investigation contract.")
        self._move(request.job_id, context, {"RUNNING"}, "FAILED")
        self.jobs[request.job_id]["failure"] = code
        return self._message(self.jobs[request.job_id])

    def CompleteInvestigationJob(self, request, context):
        job = self._job(request.job_id, context)
        if job["status"] == "COMPLETED":
            return self._message(job)
        self._move(request.job_id, context, {"RUNNING"}, "COMPLETED")
        job["result"], job["refs"] = request.result_json, list(request.evidence_references)
        return self._message(job)

    def _job(self, job_id: str, context: grpc.ServicerContext) -> dict:
        subject = _subject(context)
        job = self.jobs.get(job_id)
        if job is None:
            context.abort(grpc.StatusCode.NOT_FOUND, "Analysis job was not found.")
        if job["owner"] != subject:
            context.abort(grpc.StatusCode.PERMISSION_DENIED, "Analysis job belongs to another account.")
        return job

    def _move(self, job_id: str, context: grpc.ServicerContext, allowed: set[str], target: str):
        job = self._job(job_id, context)
        if job["status"] not in allowed:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Invalid transition.")
        job["status"], job["updated_at"] = target, now()
        return self._message(job)

    _message = staticmethod(job_message)
