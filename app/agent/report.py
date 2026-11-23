"""Entrega y validación del informe estructurado del agente."""

from typing import Any

from pydantic import ValidationError

from app.investigations.models import InvestigationReport

SUBMIT_TOOL_NAME = "submit_report"
_ID_KEYS = {"evidence_id", "report_id", "case_id", "analysis_id"}

SUBMIT_TOOL: dict[str, Any] = {
    "name": SUBMIT_TOOL_NAME,
    "description": (
        "Entrega el informe final de la investigación. Úsala una sola vez, después de consultar el caso. "
        "Cada evidencia debe citar un evidenceId recibido de una herramienta."
    ),
    "input_schema": InvestigationReport.model_json_schema(by_alias=True),
}


class ReportRejectedError(Exception):
    """El informe no cumple el formato o cita evidencias desconocidas. El mensaje va de vuelta al modelo."""


def collect_ids(data: Any) -> set[str]:
    """Reúne los identificadores citables (evidence_id, report_id, case_id, analysis_id) de un resultado."""
    found: set[str] = set()
    if isinstance(data, dict):
        for key, value in data.items():
            if key in _ID_KEYS and isinstance(value, str):
                found.add(value)
            else:
                found |= collect_ids(value)
    elif isinstance(data, list):
        for item in data:
            found |= collect_ids(item)
    return found


def validate_report(arguments: dict[str, Any], known_ids: set[str]) -> InvestigationReport:
    """Valida el informe entregado por el modelo.

    Args:
        arguments: entrada de `submit_report`.
        known_ids: identificadores devueltos por las herramientas durante esta investigación.
    Raises:
        ReportRejectedError: formato inválido o evidencia con un identificador no recibido.
    """
    try:
        report = InvestigationReport.model_validate(arguments)
    except ValidationError as exc:
        fields = ", ".join(sorted({".".join(str(p) for p in err["loc"]) for err in exc.errors()}))
        raise ReportRejectedError(f"Informe con formato inválido. Revisa: {fields}.") from exc
    unknown = sorted({e.evidence_id for e in report.evidence} - known_ids)
    if unknown:
        raise ReportRejectedError(
            "Estas evidencias citan identificadores que ninguna herramienta devolvió: "
            + ", ".join(unknown)
            + ". Usa solo identificadores recibidos o elimina esas evidencias."
        )
    return report
