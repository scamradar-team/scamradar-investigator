"""Doble de fechas y aceptación idempotente de reintentos; no sustituye PostgreSQL."""
from datetime import datetime, timezone

import grpc

from app.grpc_clients.generated import cases_pb2


def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def job_message(job):
    return cases_pb2.InvestigationJob(
        id=job["id"], status=job["status"], request_payload_json=job["payload"],
        result_json=job["result"], evidence_references=job["refs"],
        case_id=job.get("case_id", ""), attempt_count=job.get("attempts", 0),
        max_attempts=3, failure_code=job.get("failure", ""),
        created_at=job.get("created_at", ""), updated_at=job.get("updated_at", ""),
    )


def retry_job(server, request, context):
    job = server._job(request.job_id, context)
    key = (job["owner"], request.idempotency_key)
    if key in server.retries:
        if server.retries[key] != job["id"]:
            context.abort(grpc.StatusCode.ALREADY_EXISTS, "La clave corresponde a otro trabajo.")
        return job_message(job)
    if job["status"] != "FAILED" or job["attempts"] >= 3:
        context.abort(grpc.StatusCode.FAILED_PRECONDITION, "El trabajo no admite reintentos.")
    if any(other["id"] != job["id"] and other.get("case_id") == job["case_id"]
           and other["status"] in {"PENDING", "RUNNING"} for other in server.jobs.values()):
        context.abort(grpc.StatusCode.ALREADY_EXISTS, "El caso ya tiene una investigación activa.")
    server.retries[key] = job["id"]
    job.update(status="PENDING", failure="", updated_at=now())
    return job_message(job)
