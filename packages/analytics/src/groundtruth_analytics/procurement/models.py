"""Source-agnostic procurement ingestion models."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

JsonValue = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]
IssueSeverity = Literal["info", "warning", "error"]


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """A structured parser or data-quality finding."""

    severity: IssueSeverity
    code: str
    path: str
    message: str
    external_source_id: str | None = None


@dataclass(frozen=True, slots=True)
class Provenance:
    """Lineage retained on every normalized contracting process."""

    provider_key: str
    source_url: str
    external_source_id: str
    retrieved_at: datetime
    payload_hash: str
    license_name: str | None
    package_version: str | None
    release_date: datetime | None
    raw_record_type: str


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str | None


@dataclass(frozen=True, slots=True)
class NormalizedOrganization:
    external_source_id: str
    canonical_name: str
    normalized_name: str
    roles: tuple[str, ...]
    organization_type: str
    registration_id: str | None
    country_code: str | None
    address_text: str | None


@dataclass(frozen=True, slots=True)
class NormalizedBid:
    external_source_id: str
    status: str
    amount: Money | None
    submitted_at: datetime | None
    bidder_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NormalizedAward:
    external_source_id: str
    status: str
    title: str | None
    amount: Money | None
    awarded_at: datetime | None
    supplier_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NormalizedContract:
    external_source_id: str
    award_ids: tuple[str, ...]
    title: str
    description: str | None
    status: str
    amount: Money | None
    signed_at: datetime | None
    execution_start_at: datetime | None
    planned_completion_at: datetime | None
    actual_completion_at: datetime | None
    amendment_count: int | None


@dataclass(frozen=True, slots=True)
class NormalizedProcurement:
    """Canonical contracting process consumed by downstream mining code."""

    external_source_id: str
    title: str
    description: str | None
    status: str
    procurement_method: str | None
    sector: str
    country_code: str
    administrative_area: str | None
    locality: str | None
    tender_start_at: datetime | None
    tender_end_at: datetime | None
    buyer_id: str | None
    organizations: tuple[NormalizedOrganization, ...]
    bids: tuple[NormalizedBid, ...]
    awards: tuple[NormalizedAward, ...]
    contracts: tuple[NormalizedContract, ...]
    provenance: Provenance
    issues: tuple[ValidationIssue, ...]


@dataclass(frozen=True, slots=True)
class RawProcurementRecord:
    """Unmodified source object with content-addressed identity."""

    external_source_id: str
    record_type: str
    source_url: str
    retrieved_at: datetime
    payload_hash: str
    payload: dict[str, JsonValue]
    package_metadata: dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class NormalizationOutcome:
    raw: RawProcurementRecord
    normalized: NormalizedProcurement | None
    issues: tuple[ValidationIssue, ...]

    @property
    def accepted(self) -> bool:
        return self.normalized is not None and not any(
            issue.severity == "error" for issue in self.issues
        )


@dataclass(frozen=True, slots=True)
class DataQualityReport:
    provider_key: str
    source_url: str
    generated_at: datetime
    input_records: int
    accepted_records: int
    rejected_records: int
    duplicate_external_ids: int
    error_count: int
    warning_count: int
    issue_counts: dict[str, int]
    missing_optional_fields: dict[str, int]

    @property
    def valid(self) -> bool:
        return self.rejected_records == 0 and self.error_count == 0

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["generated_at"] = self.generated_at.isoformat()
        result["valid"] = self.valid
        return result


@dataclass(frozen=True, slots=True)
class IngestionResult:
    outcomes: tuple[NormalizationOutcome, ...]
    quality: DataQualityReport

    @property
    def normalized_records(self) -> tuple[NormalizedProcurement, ...]:
        return tuple(
            outcome.normalized
            for outcome in self.outcomes
            if outcome.accepted and outcome.normalized is not None
        )


def _json_ready(value: object) -> object:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, tuple):
        return [_json_ready(item) for item in value]
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    return value


def normalized_to_dict(record: NormalizedProcurement) -> dict[str, object]:
    """Serialize a canonical record without leaking source-specific names."""

    result = _json_ready(asdict(record))
    if not isinstance(result, dict):
        raise TypeError("Normalized procurement serialization must be an object")
    return result
