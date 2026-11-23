from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ReviewStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REVIEW_STATUS_UNSPECIFIED: _ClassVar[ReviewStatus]
    PENDING: _ClassVar[ReviewStatus]
    VALIDATED: _ClassVar[ReviewStatus]
    DISCARDED: _ClassVar[ReviewStatus]
REVIEW_STATUS_UNSPECIFIED: ReviewStatus
PENDING: ReviewStatus
VALIDATED: ReviewStatus
DISCARDED: ReviewStatus

class NormalizeDomainRequest(_message.Message):
    __slots__ = ("domain",)
    DOMAIN_FIELD_NUMBER: _ClassVar[int]
    domain: str
    def __init__(self, domain: _Optional[str] = ...) -> None: ...

class NormalizeDomainResponse(_message.Message):
    __slots__ = ("normalized_domain", "is_valid")
    NORMALIZED_DOMAIN_FIELD_NUMBER: _ClassVar[int]
    IS_VALID_FIELD_NUMBER: _ClassVar[int]
    normalized_domain: str
    is_valid: bool
    def __init__(self, normalized_domain: _Optional[str] = ..., is_valid: _Optional[bool] = ...) -> None: ...

class ReportDetailRequest(_message.Message):
    __slots__ = ("report_id", "domain")
    REPORT_ID_FIELD_NUMBER: _ClassVar[int]
    DOMAIN_FIELD_NUMBER: _ClassVar[int]
    report_id: str
    domain: str
    def __init__(self, report_id: _Optional[str] = ..., domain: _Optional[str] = ...) -> None: ...

class ReportDetail(_message.Message):
    __slots__ = ("report_id", "normalized_domain", "title", "description", "created_at", "review_status", "has_history", "evidence_references")
    REPORT_ID_FIELD_NUMBER: _ClassVar[int]
    NORMALIZED_DOMAIN_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    REVIEW_STATUS_FIELD_NUMBER: _ClassVar[int]
    HAS_HISTORY_FIELD_NUMBER: _ClassVar[int]
    EVIDENCE_REFERENCES_FIELD_NUMBER: _ClassVar[int]
    report_id: str
    normalized_domain: str
    title: str
    description: str
    created_at: str
    review_status: ReviewStatus
    has_history: bool
    evidence_references: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, report_id: _Optional[str] = ..., normalized_domain: _Optional[str] = ..., title: _Optional[str] = ..., description: _Optional[str] = ..., created_at: _Optional[str] = ..., review_status: _Optional[_Union[ReviewStatus, str]] = ..., has_history: _Optional[bool] = ..., evidence_references: _Optional[_Iterable[str]] = ...) -> None: ...

class ReportHistoryRequest(_message.Message):
    __slots__ = ("domain", "page_size", "page_token")
    DOMAIN_FIELD_NUMBER: _ClassVar[int]
    PAGE_SIZE_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    domain: str
    page_size: int
    page_token: int
    def __init__(self, domain: _Optional[str] = ..., page_size: _Optional[int] = ..., page_token: _Optional[int] = ...) -> None: ...

class ReportHistoryResponse(_message.Message):
    __slots__ = ("items", "total_count", "next_page_token", "pending_items", "validated_items", "pending_count", "validated_count")
    ITEMS_FIELD_NUMBER: _ClassVar[int]
    TOTAL_COUNT_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    PENDING_ITEMS_FIELD_NUMBER: _ClassVar[int]
    VALIDATED_ITEMS_FIELD_NUMBER: _ClassVar[int]
    PENDING_COUNT_FIELD_NUMBER: _ClassVar[int]
    VALIDATED_COUNT_FIELD_NUMBER: _ClassVar[int]
    items: _containers.RepeatedCompositeFieldContainer[ReportDetail]
    total_count: int
    next_page_token: str
    pending_items: _containers.RepeatedCompositeFieldContainer[ReportDetail]
    validated_items: _containers.RepeatedCompositeFieldContainer[ReportDetail]
    pending_count: int
    validated_count: int
    def __init__(self, items: _Optional[_Iterable[_Union[ReportDetail, _Mapping]]] = ..., total_count: _Optional[int] = ..., next_page_token: _Optional[str] = ..., pending_items: _Optional[_Iterable[_Union[ReportDetail, _Mapping]]] = ..., validated_items: _Optional[_Iterable[_Union[ReportDetail, _Mapping]]] = ..., pending_count: _Optional[int] = ..., validated_count: _Optional[int] = ...) -> None: ...

class ReviewAdministrativeRequest(_message.Message):
    __slots__ = ("report_id", "status", "reviewer", "comment")
    REPORT_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REVIEWER_FIELD_NUMBER: _ClassVar[int]
    COMMENT_FIELD_NUMBER: _ClassVar[int]
    report_id: str
    status: ReviewStatus
    reviewer: str
    comment: str
    def __init__(self, report_id: _Optional[str] = ..., status: _Optional[_Union[ReviewStatus, str]] = ..., reviewer: _Optional[str] = ..., comment: _Optional[str] = ...) -> None: ...

class ReviewAdministrativeResponse(_message.Message):
    __slots__ = ("success", "report_id", "status", "updated_at")
    SUCCESS_FIELD_NUMBER: _ClassVar[int]
    REPORT_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    success: bool
    report_id: str
    status: ReviewStatus
    updated_at: str
    def __init__(self, success: _Optional[bool] = ..., report_id: _Optional[str] = ..., status: _Optional[_Union[ReviewStatus, str]] = ..., updated_at: _Optional[str] = ...) -> None: ...
