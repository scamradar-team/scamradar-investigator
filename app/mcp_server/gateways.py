"""Puertos hacia los servicios de negocio usados por las herramientas MCP.

Las herramientas no acceden a bases de datos: consultan a los servicios por gRPC
(`app/grpc_clients/`). Si un destino gRPC no está configurado se usan las implementaciones
`Unconfigured*`, que fallan de forma explícita en lugar de inventar datos.
"""

from dataclasses import dataclass, field
from typing import Protocol

from app.identity import IdentityContext
from app.investigations.gateway import InvestigationGateway, UnconfiguredInvestigationGateway
from app.mcp_server.views import (
    ActivatedRuleView,
    AnalysisView,
    CaseView,
    DomainReport,
    EvidenceItem,
    RelatedCaseView,
    ReportDetailView,
)

__all__ = [
    "ActivatedRuleView", "AnalysisGateway", "AnalysisView", "CaseGateway", "CaseNotFoundError", "CaseView",
    "DomainReport", "EvidenceItem", "GatewayUnavailableError", "Gateways", "RelatedCaseView", "ReportDetailView", "ReportNotFoundError",
    "ReportsGateway",
]


class CaseNotFoundError(Exception):
    """El caso no existe o no pertenece al usuario de la investigación (no se distingue)."""


class ReportNotFoundError(Exception):
    """El reporte no existe para el dominio indicado (o sus identificadores no son válidos)."""


class GatewayUnavailableError(Exception):
    """El servicio de origen no está disponible o no está configurado."""


class CaseGateway(Protocol):
    """Consulta casos en scamradar-analysis respetando la propiedad del caso."""

    async def get_case(self, case_id: str, identity: IdentityContext) -> CaseView:
        """Devuelve el caso si pertenece a `identity.subject_id`.

        Raises: CaseNotFoundError, GatewayUnavailableError.
        """
        ...

    async def find_related_cases(self, case_id: str, identity: IdentityContext) -> list[RelatedCaseView]:
        """Otros casos del mismo usuario con igual dominio o vendedor declarado normalizado.

        Raises: CaseNotFoundError, GatewayUnavailableError.
        """
        ...


class AnalysisGateway(Protocol):
    """Consulta el análisis por reglas en scamradar-analysis."""

    async def get_analysis(self, case_id: str, identity: IdentityContext) -> AnalysisView | None:
        """Devuelve el análisis, o None si el caso aún no fue analizado.

        Raises: CaseNotFoundError, GatewayUnavailableError.
        """
        ...


class ReportsGateway(Protocol):
    """Consulta antecedentes por dominio normalizado en scamradar-reports."""

    async def find_domain_reports(self, domain: str) -> list[DomainReport]:
        """Raises: GatewayUnavailableError."""
        ...

    async def get_report_details(self, report_id: str, domain: str) -> ReportDetailView:
        """Detalle de un reporte de ese dominio. Raises: ReportNotFoundError, GatewayUnavailableError."""
        ...


class UnconfiguredCaseGateway:
    """Se usa cuando no se configuró ANALYSIS_GRPC_TARGET."""

    async def get_case(self, case_id: str, identity: IdentityContext) -> CaseView:
        raise GatewayUnavailableError("La consulta de casos a scamradar-analysis no está configurada (ANALYSIS_GRPC_TARGET).")

    async def find_related_cases(self, case_id: str, identity: IdentityContext) -> list[RelatedCaseView]:
        raise GatewayUnavailableError("La consulta de casos a scamradar-analysis no está configurada (ANALYSIS_GRPC_TARGET).")


class UnconfiguredAnalysisGateway:
    """Se usa cuando no se configuró ANALYSIS_GRPC_TARGET."""

    async def get_analysis(self, case_id: str, identity: IdentityContext) -> AnalysisView | None:
        raise GatewayUnavailableError("La consulta de análisis a scamradar-analysis no está configurada (ANALYSIS_GRPC_TARGET).")


class UnconfiguredReportsGateway:
    """Se usa cuando no se configuró REPORTS_GRPC_TARGET."""

    async def find_domain_reports(self, domain: str) -> list[DomainReport]:
        raise GatewayUnavailableError("La consulta de reportes a scamradar-reports no está configurada (REPORTS_GRPC_TARGET).")

    async def get_report_details(self, report_id: str, domain: str) -> ReportDetailView:
        raise GatewayUnavailableError("La consulta de reportes a scamradar-reports no está configurada (REPORTS_GRPC_TARGET).")


@dataclass
class Gateways:
    """Conjunto de accesos a servicios que usan las herramientas MCP y la entrada REST."""

    cases: CaseGateway = field(default_factory=UnconfiguredCaseGateway)
    analysis: AnalysisGateway = field(default_factory=UnconfiguredAnalysisGateway)
    reports: ReportsGateway = field(default_factory=UnconfiguredReportsGateway)
    investigations: InvestigationGateway = field(default_factory=UnconfiguredInvestigationGateway)
