"""Modelos de investigaciones, alineados con scamradar-bff/contracts/schema/investigations.graphql."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Base de los modelos expuestos por REST: JSON en camelCase y sin campos desconocidos."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class InvestigationStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class FailureCode(StrEnum):
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    TIME_LIMIT_EXCEEDED = "TIME_LIMIT_EXCEEDED"
    TOOL_UNAVAILABLE = "TOOL_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class IdentityContext(ApiModel):
    """IdentityContextV1 del BFF (docs/authorization.md): lo arma el BFF desde el JWT verificado."""

    subject_id: str = Field(min_length=1, max_length=128)
    role: Literal["USER", "ADMIN"]
    correlation_id: str = Field(min_length=1, max_length=128)
    auth_version: Literal[1]


class EvidenceReference(ApiModel):
    """Evidencia citada por el informe; `evidence_id` debe existir en los datos consultados."""

    source: str = Field(min_length=1, max_length=64)
    evidence_id: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=500)


class InvestigationReport(ApiModel):
    """Informe estructurado. No certifica seguridad ni afirma fraude por señales aisladas."""

    summary: str = Field(min_length=1, max_length=2000)
    evidence: list[EvidenceReference] = Field(max_length=30)
    contradictions: list[str] = Field(max_length=20)
    missing_information: list[str] = Field(max_length=20)
    recommended_checks: list[str] = Field(max_length=20)


class Investigation(ApiModel):
    """Trabajo de investigación tal como lo persiste analysis y lo proyecta el BFF."""

    id: str
    case_id: str
    status: InvestigationStatus
    attempt: int = Field(ge=1)
    created_at: str
    updated_at: str
    failure_code: FailureCode | None = None
    report: InvestigationReport | None = None


class StartInvestigationRequest(ApiModel):
    case_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    idempotency_key: str = Field(min_length=1, max_length=128)
    identity: IdentityContext


class RetryInvestigationRequest(ApiModel):
    idempotency_key: str = Field(min_length=1, max_length=128)
    identity: IdentityContext
