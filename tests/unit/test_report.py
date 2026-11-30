"""Validación del informe y recolección de identificadores citables."""

import pytest

from app.agent.report import SUBMIT_TOOL, ReportRejectedError, collect_ids, validate_report


def test_collect_ids_walks_nested_results() -> None:
    data = {"case_id": "c1", "analysis": {"analysis_id": "a1", "evidence": [{"evidence_id": "e1"}, {"evidence_id": 7}]},
            "reports": [{"report_id": "r1", "status": "PENDING"}]}
    assert collect_ids(data) == {"c1", "a1", "e1", "r1"}


def test_schema_uses_camel_case_and_requires_all_sections() -> None:
    schema = SUBMIT_TOOL["input_schema"]
    assert set(schema["required"]) == {"summary", "evidence", "contradictions", "missingInformation", "recommendedChecks"}


def test_rejects_malformed_report_naming_the_fields() -> None:
    with pytest.raises(ReportRejectedError, match="summary"):
        validate_report({"evidence": [], "contradictions": [], "missingInformation": [], "recommendedChecks": [], "extra": 1}, set())


def _report(source: str) -> dict:
    return {"summary": "Una señal; no prueba fraude.", "contradictions": [], "missingInformation": [],
            "recommendedChecks": [], "evidence": [{"source": source, "evidenceId": "e1", "description": "Pide anticipo."}]}


def test_schema_limits_evidence_source_to_contract_services() -> None:
    schema = SUBMIT_TOOL["input_schema"]
    source = schema["$defs"]["EvidenceReference"]["properties"]["source"]
    assert source["enum"] == ["analysis", "reports"]


@pytest.mark.parametrize("source", ["analysis", "reports"])
def test_accepts_contract_sources(source: str) -> None:
    assert validate_report(_report(source), {"e1"}).evidence[0].source == source


@pytest.mark.parametrize("source", ["get_case", "get_analysis_evidence", "case", ""])
def test_rejects_tool_names_as_source_so_the_model_corrects_it(source: str) -> None:
    with pytest.raises(ReportRejectedError, match=r"evidence\.0\.source"):
        validate_report(_report(source), {"e1"})
