"""Dobles en memoria de analysis y reports. Demuestran el recorrido, no la integración gRPC real."""

import itertools
from datetime import UTC, datetime

from app.identity import IdentityContext
from app.investigations.gateway import InvestigationConflictError, InvestigationNotFoundError
from app.investigations.models import FailureCode, Investigation, InvestigationReport, InvestigationStatus
from app.mcp_server.gateways import (
    AnalysisView, CaseNotFoundError, CaseView, DomainReport, EvidenceItem, Gateways, RelatedCaseView, ReportDetailView,
    ReportNotFoundError,
)
from app.mcp_server.related_cases import find_related

OWNER = "5f0c2a8e-1b3d-4c6e-9f7a-0b1c2d3e4f50"
OTHER = "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d"


def identity_for(subject_id: str = OWNER) -> IdentityContext:
    """Identidad v1 válida para pruebas (UUID, como exige analysis)."""
    return IdentityContext(subject_id=subject_id, role="USER", correlation_id="12c9d710-8f18-42c8-9459-4b1a69cecc23", auth_version=1)
_ACTIVE = {InvestigationStatus.PENDING, InvestigationStatus.RUNNING}


def _now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class InMemoryBackend:
    """Implementa los cuatro puertos sobre diccionarios, con las reglas que debe aplicar analysis."""

    def __init__(self) -> None:
        self.cases: dict[str, tuple[str, CaseView]] = {}
        self.analyses: dict[str, AnalysisView] = {}
        self.reports: dict[str, list[DomainReport]] = {}
        self.investigations: dict[str, Investigation] = {}
        self.owners: dict[str, str] = {}
        self.keys: dict[tuple[str, str], tuple[str, str]] = {}
        self._ids = itertools.count(1)
        self.add_case("case_01", OWNER, "Gana dinero rápido: envía el código que te llegó por SMS", "https://tienda.example.test/promo")
        self.analyses["case_01"] = AnalysisView(
            case_id="case_01", analysis_id="analysis_01", score=70, rules_version="1.0.0",
            evidence=[EvidenceItem(evidence_id="ev_code", rule_id="credential_request", description="Solicita un código de verificación.")],
        )
        self.reports["tienda.example.test"] = [
            DomainReport(report_id="rep_ok", status="VALIDATED", created_at="2026-11-01T00:00:00Z"),
            DomainReport(report_id="rep_pending", status="PENDING", created_at="2026-11-05T00:00:00Z"),
        ]
        self.report_details: dict[tuple[str, str], ReportDetailView] = {
            ("rep_pending", "tienda.example.test"): ReportDetailView(
                report_id="rep_pending", domain="tienda.example.test", status="PENDING", verified=False,
                created_at="2026-11-05T00:00:00Z", title="Cobro por adelantado", description="Pidieron transferir antes.",
                evidence_count=1,
            ),
        }

    def add_case(self, case_id: str, owner: str, text: str, url: str | None = None) -> None:
        self.cases[case_id] = (owner, CaseView(case_id=case_id, offer_text=text, offer_url=url, created_at=_now()))

    def gateways(self) -> Gateways:
        return Gateways(cases=self, analysis=self, reports=self, investigations=self)

    async def get_case(self, case_id: str, identity: IdentityContext) -> CaseView:
        owner, case = self.cases.get(case_id, (None, None))
        if case is None or owner != identity.subject_id:
            raise CaseNotFoundError(case_id)
        return case

    async def find_related_cases(self, case_id: str, identity: IdentityContext) -> list[RelatedCaseView]:
        target = await self.get_case(case_id, identity)
        return find_related(target, (case for owner, case in self.cases.values() if owner == identity.subject_id))

    async def get_analysis(self, case_id: str, identity: IdentityContext) -> AnalysisView | None:
        await self.get_case(case_id, identity)
        return self.analyses.get(case_id)

    async def find_domain_reports(self, domain: str) -> list[DomainReport]:
        return self.reports.get(domain, [])

    async def get_report_details(self, report_id: str, domain: str) -> ReportDetailView:
        detail = self.report_details.get((report_id, domain))
        if detail is None:
            raise ReportNotFoundError(report_id)
        return detail

    def _owned(self, investigation_id: str, subject_id: str) -> Investigation:
        if self.owners.get(investigation_id) != subject_id:
            raise InvestigationNotFoundError(investigation_id)
        return self.investigations[investigation_id]

    def _update(self, investigation_id: str, **changes: object) -> Investigation:
        updated = self.investigations[investigation_id].model_copy(update={**changes, "updated_at": _now()})
        self.investigations[investigation_id] = updated
        return updated

    async def create(self, case_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        subject_id = identity.subject_id
        if self.cases.get(case_id, (None, None))[0] != subject_id:
            raise InvestigationNotFoundError(case_id)
        previous = self.keys.get((subject_id, idempotency_key))
        if previous:
            if previous[0] != f"start:{case_id}":
                raise InvestigationConflictError("clave usada con otros datos")
            return self.investigations[previous[1]], False
        if any(i.case_id == case_id and i.status in _ACTIVE for i in self.investigations.values()):
            raise InvestigationConflictError("ya hay un trabajo activo")
        new_id = f"inv_{next(self._ids)}"
        now = _now()
        self.investigations[new_id] = Investigation(
            id=new_id, case_id=case_id, status=InvestigationStatus.PENDING, attempt=1, created_at=now, updated_at=now
        )
        self.owners[new_id] = subject_id
        self.keys[(subject_id, idempotency_key)] = (f"start:{case_id}", new_id)
        return self.investigations[new_id], True

    async def retry(self, investigation_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        subject_id = identity.subject_id
        current = self._owned(investigation_id, subject_id)
        previous = self.keys.get((subject_id, idempotency_key))
        if previous:
            if previous != (f"retry:{investigation_id}", investigation_id):
                raise InvestigationConflictError("clave usada con otros datos")
            return current, False
        if current.status != InvestigationStatus.FAILED:
            raise InvestigationConflictError("solo se reintenta desde FAILED")
        self.keys[(subject_id, idempotency_key)] = (f"retry:{investigation_id}", investigation_id)
        updated = self._update(investigation_id, status=InvestigationStatus.PENDING, attempt=current.attempt + 1, failure_code=None)
        return updated, True

    async def mark_running(self, investigation_id: str, identity: IdentityContext) -> None:
        if self._owned(investigation_id, identity.subject_id).status != InvestigationStatus.PENDING:
            raise InvestigationConflictError("solo se toma un trabajo PENDING")
        self._update(investigation_id, status=InvestigationStatus.RUNNING)

    async def complete(self, investigation_id: str, identity: IdentityContext, report: InvestigationReport) -> None:
        current = self._owned(investigation_id, identity.subject_id)
        if current.status == InvestigationStatus.COMPLETED:
            return
        if current.status != InvestigationStatus.RUNNING:
            raise InvestigationConflictError("estado inválido")
        self._update(investigation_id, status=InvestigationStatus.COMPLETED, report=report)

    async def fail(self, investigation_id: str, identity: IdentityContext, code: FailureCode) -> None:
        self._update(investigation_id, status=InvestigationStatus.FAILED, failure_code=code)
