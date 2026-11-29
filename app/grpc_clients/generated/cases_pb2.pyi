from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class CaseStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PENDING: _ClassVar[CaseStatus]; ANALYZING: _ClassVar[CaseStatus]; COMPLETED: _ClassVar[CaseStatus]; FAILED: _ClassVar[CaseStatus]

class RiskBand(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LOW: _ClassVar[RiskBand]; MEDIUM: _ClassVar[RiskBand]; HIGH: _ClassVar[RiskBand]
PENDING: CaseStatus
ANALYZING: CaseStatus
COMPLETED: CaseStatus
FAILED: CaseStatus
LOW: RiskBand
MEDIUM: RiskBand
HIGH: RiskBand

class CreateCaseRequest(_message.Message):
    __slots__ = ("offer_text", "offer_url", "declared_seller")
    OFFER_TEXT_FIELD_NUMBER: _ClassVar[int]; OFFER_URL_FIELD_NUMBER: _ClassVar[int]; DECLARED_SELLER_FIELD_NUMBER: _ClassVar[int]; offer_text: str
    offer_url: str; declared_seller: str
    def __init__(self, offer_text: _Optional[str] = ..., offer_url: _Optional[str] = ..., declared_seller: _Optional[str] = ...) -> None: ...

class CaseRequest(_message.Message):
    __slots__ = ("case_id",)
    CASE_ID_FIELD_NUMBER: _ClassVar[int]; case_id: str
    def __init__(self, case_id: _Optional[str] = ...) -> None: ...

class PageRequest(_message.Message):
    __slots__ = ("first", "after")
    FIRST_FIELD_NUMBER: _ClassVar[int]; AFTER_FIELD_NUMBER: _ClassVar[int]; first: int; after: str
    def __init__(self, first: _Optional[int] = ..., after: _Optional[str] = ...) -> None: ...

class ListCasesRequest(_message.Message):
    __slots__ = ("page",)
    PAGE_FIELD_NUMBER: _ClassVar[int]; page: PageRequest
    def __init__(self, page: _Optional[_Union[PageRequest, _Mapping]] = ...) -> None: ...

class PageInfo(_message.Message):
    __slots__ = ("end_cursor", "has_next_page")
    END_CURSOR_FIELD_NUMBER: _ClassVar[int]; HAS_NEXT_PAGE_FIELD_NUMBER: _ClassVar[int]; end_cursor: str; has_next_page: bool
    def __init__(self, end_cursor: _Optional[str] = ..., has_next_page: _Optional[bool] = ...) -> None: ...

class CaseConnection(_message.Message):
    __slots__ = ("nodes", "page_info")
    NODES_FIELD_NUMBER: _ClassVar[int]; PAGE_INFO_FIELD_NUMBER: _ClassVar[int]; nodes: _containers.RepeatedCompositeFieldContainer[Case]; page_info: PageInfo
    def __init__(self, nodes: _Optional[_Iterable[_Union[Case, _Mapping]]] = ..., page_info: _Optional[_Union[PageInfo, _Mapping]] = ...) -> None: ...

class Case(_message.Message):
    __slots__ = ("id", "offer_text", "offer_url", "declared_seller", "domain", "status", "created_at", "updated_at")
    ID_FIELD_NUMBER: _ClassVar[int]; OFFER_TEXT_FIELD_NUMBER: _ClassVar[int]; OFFER_URL_FIELD_NUMBER: _ClassVar[int]; DECLARED_SELLER_FIELD_NUMBER: _ClassVar[int]
    DOMAIN_FIELD_NUMBER: _ClassVar[int]; STATUS_FIELD_NUMBER: _ClassVar[int]; CREATED_AT_FIELD_NUMBER: _ClassVar[int]; UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    id: str; offer_text: str; offer_url: str; declared_seller: str
    domain: str; status: CaseStatus; created_at: str; updated_at: str
    def __init__(self, id: _Optional[str] = ..., offer_text: _Optional[str] = ..., offer_url: _Optional[str] = ..., declared_seller: _Optional[str] = ..., domain: _Optional[str] = ..., status: _Optional[_Union[CaseStatus, str]] = ..., created_at: _Optional[str] = ..., updated_at: _Optional[str] = ...) -> None: ...

class Evidence(_message.Message):
    __slots__ = ("id", "rule_id", "description", "excerpt")
    ID_FIELD_NUMBER: _ClassVar[int]; RULE_ID_FIELD_NUMBER: _ClassVar[int]; DESCRIPTION_FIELD_NUMBER: _ClassVar[int]; EXCERPT_FIELD_NUMBER: _ClassVar[int]
    id: str; rule_id: str; description: str; excerpt: str
    def __init__(self, id: _Optional[str] = ..., rule_id: _Optional[str] = ..., description: _Optional[str] = ..., excerpt: _Optional[str] = ...) -> None: ...

class ActivatedRule(_message.Message):
    __slots__ = ("id", "version", "description", "weight", "evidence_ids")
    ID_FIELD_NUMBER: _ClassVar[int]; VERSION_FIELD_NUMBER: _ClassVar[int]; DESCRIPTION_FIELD_NUMBER: _ClassVar[int]; WEIGHT_FIELD_NUMBER: _ClassVar[int]
    EVIDENCE_IDS_FIELD_NUMBER: _ClassVar[int]; id: str; version: str; description: str
    weight: int; evidence_ids: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, id: _Optional[str] = ..., version: _Optional[str] = ..., description: _Optional[str] = ..., weight: _Optional[int] = ..., evidence_ids: _Optional[_Iterable[str]] = ...) -> None: ...

class Thresholds(_message.Message):
    __slots__ = ("medium_from", "high_from")
    MEDIUM_FROM_FIELD_NUMBER: _ClassVar[int]; HIGH_FROM_FIELD_NUMBER: _ClassVar[int]; medium_from: int; high_from: int
    def __init__(self, medium_from: _Optional[int] = ..., high_from: _Optional[int] = ...) -> None: ...

class Analysis(_message.Message):
    __slots__ = ("id", "case_id", "score", "band", "rules_version", "thresholds", "activated_rules", "evidence", "completed_at", "pending_reports", "validated_reports", "pending_report_count", "validated_report_count", "total_report_count")
    ID_FIELD_NUMBER: _ClassVar[int]; CASE_ID_FIELD_NUMBER: _ClassVar[int]; SCORE_FIELD_NUMBER: _ClassVar[int]; BAND_FIELD_NUMBER: _ClassVar[int]
    RULES_VERSION_FIELD_NUMBER: _ClassVar[int]; THRESHOLDS_FIELD_NUMBER: _ClassVar[int]; ACTIVATED_RULES_FIELD_NUMBER: _ClassVar[int]; EVIDENCE_FIELD_NUMBER: _ClassVar[int]
    COMPLETED_AT_FIELD_NUMBER: _ClassVar[int]; PENDING_REPORTS_FIELD_NUMBER: _ClassVar[int]; VALIDATED_REPORTS_FIELD_NUMBER: _ClassVar[int]; PENDING_REPORT_COUNT_FIELD_NUMBER: _ClassVar[int]
    VALIDATED_REPORT_COUNT_FIELD_NUMBER: _ClassVar[int]; TOTAL_REPORT_COUNT_FIELD_NUMBER: _ClassVar[int]; id: str; case_id: str
    score: int; band: RiskBand; rules_version: str; thresholds: Thresholds
    activated_rules: _containers.RepeatedCompositeFieldContainer[ActivatedRule]; evidence: _containers.RepeatedCompositeFieldContainer[Evidence]; completed_at: str; pending_reports: _containers.RepeatedCompositeFieldContainer[ReportHistoryItem]
    validated_reports: _containers.RepeatedCompositeFieldContainer[ReportHistoryItem]; pending_report_count: int; validated_report_count: int; total_report_count: int
    def __init__(self, id: _Optional[str] = ..., case_id: _Optional[str] = ..., score: _Optional[int] = ..., band: _Optional[_Union[RiskBand, str]] = ..., rules_version: _Optional[str] = ..., thresholds: _Optional[_Union[Thresholds, _Mapping]] = ..., activated_rules: _Optional[_Iterable[_Union[ActivatedRule, _Mapping]]] = ..., evidence: _Optional[_Iterable[_Union[Evidence, _Mapping]]] = ..., completed_at: _Optional[str] = ..., pending_reports: _Optional[_Iterable[_Union[ReportHistoryItem, _Mapping]]] = ..., validated_reports: _Optional[_Iterable[_Union[ReportHistoryItem, _Mapping]]] = ..., pending_report_count: _Optional[int] = ..., validated_report_count: _Optional[int] = ..., total_report_count: _Optional[int] = ...) -> None: ...

class ReportHistoryItem(_message.Message):
    __slots__ = ("report_id", "title", "description", "evidence_references")
    REPORT_ID_FIELD_NUMBER: _ClassVar[int]; TITLE_FIELD_NUMBER: _ClassVar[int]; DESCRIPTION_FIELD_NUMBER: _ClassVar[int]; EVIDENCE_REFERENCES_FIELD_NUMBER: _ClassVar[int]
    report_id: str; title: str; description: str; evidence_references: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, report_id: _Optional[str] = ..., title: _Optional[str] = ..., description: _Optional[str] = ..., evidence_references: _Optional[_Iterable[str]] = ...) -> None: ...

class AnalysisReply(_message.Message):
    __slots__ = ("found", "analysis")
    FOUND_FIELD_NUMBER: _ClassVar[int]; ANALYSIS_FIELD_NUMBER: _ClassVar[int]; found: bool; analysis: Analysis
    def __init__(self, found: _Optional[bool] = ..., analysis: _Optional[_Union[Analysis, _Mapping]] = ...) -> None: ...

class CreateInvestigationJobRequest(_message.Message):
    __slots__ = ("idempotency_key", "request_payload_json", "case_id")
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]; REQUEST_PAYLOAD_JSON_FIELD_NUMBER: _ClassVar[int]; CASE_ID_FIELD_NUMBER: _ClassVar[int]; idempotency_key: str
    request_payload_json: str; case_id: str
    def __init__(self, idempotency_key: _Optional[str] = ..., request_payload_json: _Optional[str] = ..., case_id: _Optional[str] = ...) -> None: ...

class InvestigationJobRequest(_message.Message):
    __slots__ = ("job_id", "failure_code")
    JOB_ID_FIELD_NUMBER: _ClassVar[int]; FAILURE_CODE_FIELD_NUMBER: _ClassVar[int]; job_id: str; failure_code: str
    def __init__(self, job_id: _Optional[str] = ..., failure_code: _Optional[str] = ...) -> None: ...

class RetryInvestigationJobRequest(_message.Message):
    __slots__ = ("job_id", "idempotency_key")
    JOB_ID_FIELD_NUMBER: _ClassVar[int]; IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]; job_id: str; idempotency_key: str
    def __init__(self, job_id: _Optional[str] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class CompleteInvestigationJobRequest(_message.Message):
    __slots__ = ("job_id", "result_json", "evidence_references")
    JOB_ID_FIELD_NUMBER: _ClassVar[int]; RESULT_JSON_FIELD_NUMBER: _ClassVar[int]; EVIDENCE_REFERENCES_FIELD_NUMBER: _ClassVar[int]; job_id: str
    result_json: str; evidence_references: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, job_id: _Optional[str] = ..., result_json: _Optional[str] = ..., evidence_references: _Optional[_Iterable[str]] = ...) -> None: ...

class InvestigationJob(_message.Message):
    __slots__ = ("id", "status", "request_payload_json", "result_json", "evidence_references", "case_id", "attempt_count", "max_attempts", "failure_code", "created_at", "updated_at")
    ID_FIELD_NUMBER: _ClassVar[int]; STATUS_FIELD_NUMBER: _ClassVar[int]; REQUEST_PAYLOAD_JSON_FIELD_NUMBER: _ClassVar[int]; RESULT_JSON_FIELD_NUMBER: _ClassVar[int]
    EVIDENCE_REFERENCES_FIELD_NUMBER: _ClassVar[int]; CASE_ID_FIELD_NUMBER: _ClassVar[int]; ATTEMPT_COUNT_FIELD_NUMBER: _ClassVar[int]; MAX_ATTEMPTS_FIELD_NUMBER: _ClassVar[int]
    FAILURE_CODE_FIELD_NUMBER: _ClassVar[int]; CREATED_AT_FIELD_NUMBER: _ClassVar[int]; UPDATED_AT_FIELD_NUMBER: _ClassVar[int]; id: str
    status: str; request_payload_json: str; result_json: str; evidence_references: _containers.RepeatedScalarFieldContainer[str]
    case_id: str; attempt_count: int; max_attempts: int; failure_code: str
    created_at: str; updated_at: str
    def __init__(self, id: _Optional[str] = ..., status: _Optional[str] = ..., request_payload_json: _Optional[str] = ..., result_json: _Optional[str] = ..., evidence_references: _Optional[_Iterable[str]] = ..., case_id: _Optional[str] = ..., attempt_count: _Optional[int] = ..., max_attempts: _Optional[int] = ..., failure_code: _Optional[str] = ..., created_at: _Optional[str] = ..., updated_at: _Optional[str] = ...) -> None: ...
