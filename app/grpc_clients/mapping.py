"""Conversión de mensajes gRPC de analysis y reports a las vistas que usa el investigador."""

import json
from datetime import UTC, datetime

from pydantic import ValidationError

from app.grpc_clients.generated import cases_pb2, reports_pb2
from app.investigations.models import FailureCode, Investigation, InvestigationReport, InvestigationStatus
from app.mcp_server.views import ActivatedRuleView, AnalysisView, CaseView, DomainReport, EvidenceItem

# Clave del payload del trabajo en analysis que guarda el caso investigado.
CASE_KEY = "caseId"
PAYLOAD_KIND = "investigation"


class UnexpectedResponseError(ValueError):
    """analysis o reports devolvió datos que no cumplen el formato esperado."""


def to_case(message: cases_pb2.Case) -> CaseView:
    return CaseView(
        case_id=message.id,
        offer_text=message.offer_text,
        offer_url=message.offer_url if message.HasField("offer_url") else None,
        domain=message.domain if message.HasField("domain") else None,
        declared_seller=message.declared_seller or None,
        created_at=message.created_at,
    )


def to_analysis(message: cases_pb2.Analysis) -> AnalysisView:
    try:
        return AnalysisView(
            case_id=message.case_id,
            analysis_id=message.id,
            score=message.score,
            band=cases_pb2.RiskBand.Name(message.band),
            rules_version=message.rules_version,
            activated_rules=[
                ActivatedRuleView(rule_id=r.id, description=r.description, weight=r.weight, evidence_ids=list(r.evidence_ids))
                for r in message.activated_rules
            ],
            evidence=[
                EvidenceItem(evidence_id=e.id, rule_id=e.rule_id, description=e.description, excerpt=e.excerpt or None)
                for e in message.evidence
            ],
        )
    except ValidationError as exc:
        raise UnexpectedResponseError("Análisis con formato inesperado.") from exc


def to_domain_reports(items: list[reports_pb2.ReportDetail]) -> list[DomainReport]:
    """Proyección mínima: sin título, descripción ni identidad del denunciante."""
    reports: list[DomainReport] = []
    for item in items:
        status = reports_pb2.ReviewStatus.Name(item.review_status)
        if status in {"PENDING", "VALIDATED", "DISCARDED"}:
            reports.append(DomainReport(report_id=item.report_id, status=status, created_at=item.created_at))  # type: ignore[arg-type]
    return reports


def job_payload(case_id: str) -> str:
    """Payload que se guarda con el trabajo; analysis lo usa para la idempotencia por clave."""
    return json.dumps({"kind": PAYLOAD_KIND, CASE_KEY: case_id}, sort_keys=True, separators=(",", ":"))


def to_investigation(job: cases_pb2.InvestigationJob) -> Investigation:
    """Convierte un trabajo de analysis en la `Investigation` que espera el BFF.

    analysis aún no guarda intento, código de fallo ni fechas (ver docs/persistencia-investigaciones.md):
    `attempt` es 1, un FAILED se informa como INTERNAL_ERROR y las fechas son las de la respuesta.
    """
    try:
        payload = json.loads(job.request_payload_json or "{}")
        status = InvestigationStatus(job.status)
    except (json.JSONDecodeError, ValueError) as exc:
        raise UnexpectedResponseError("Trabajo con formato inesperado.") from exc
    if not isinstance(payload, dict) or payload.get("kind") != PAYLOAD_KIND or not isinstance(payload.get(CASE_KEY), str):
        raise UnexpectedResponseError("El trabajo no corresponde a una investigación.")
    report = None
    if status == InvestigationStatus.COMPLETED:
        try:
            report = InvestigationReport.model_validate_json(job.result_json)
        except ValidationError as exc:
            raise UnexpectedResponseError("Informe guardado con formato inesperado.") from exc
    now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    return Investigation(
        id=job.id,
        case_id=payload[CASE_KEY],
        status=status,
        attempt=1,
        created_at=now,
        updated_at=now,
        failure_code=FailureCode.INTERNAL_ERROR if status == InvestigationStatus.FAILED else None,
        report=report,
    )


def report_json(report: InvestigationReport) -> str:
    return report.model_dump_json(by_alias=True)
