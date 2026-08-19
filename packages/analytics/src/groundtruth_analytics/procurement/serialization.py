"""Read canonical normalized procurement bundles for downstream batch stages."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import cast

from groundtruth_analytics.procurement.models import (
    IssueSeverity,
    Money,
    NormalizedAward,
    NormalizedBid,
    NormalizedContract,
    NormalizedOrganization,
    NormalizedProcurement,
    Provenance,
    ValidationIssue,
)


def _object(value: object, path: str) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ValueError(f"{path} must be an object")
    return cast(dict[str, object], value)


def _objects(value: object, path: str) -> list[dict[str, object]]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{path} must be a list")
    return [_object(item, f"{path}[]") for item in value]


def _required_text(value: object, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path} must be a non-empty string")
    return value.strip()


def _optional_text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _date(value: object, path: str) -> datetime | None:
    text = _optional_text(value)
    if text is None:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{path} must be ISO 8601") from error


def _required_date(value: object, path: str) -> datetime:
    parsed = _date(value, path)
    if parsed is None:
        raise ValueError(f"{path} is required")
    return parsed


def _string_tuple(value: object, path: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{path} must be a string list")
    return tuple(cast(list[str], value))


def _optional_int(value: object, path: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise ValueError(f"{path} must be an integer")
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{path} must be an integer") from error


def _money(value: object, path: str) -> Money | None:
    if value is None:
        return None
    item = _object(value, path)
    try:
        amount = Decimal(str(item.get("amount")))
    except InvalidOperation as error:
        raise ValueError(f"{path}.amount must be decimal") from error
    return Money(amount=amount, currency=_optional_text(item.get("currency")))


def normalized_from_dict(value: object, path: str = "$.records[]") -> NormalizedProcurement:
    item = _object(value, path)
    provenance_value = _object(item.get("provenance"), f"{path}.provenance")
    issues: list[ValidationIssue] = []
    for issue_value in _objects(item.get("issues"), f"{path}.issues"):
        severity = _required_text(issue_value.get("severity"), f"{path}.issues[].severity")
        if severity not in {"info", "warning", "error"}:
            raise ValueError(f"{path}.issues[].severity is invalid")
        issues.append(
            ValidationIssue(
                severity=cast(IssueSeverity, severity),
                code=_required_text(issue_value.get("code"), f"{path}.issues[].code"),
                path=_required_text(issue_value.get("path"), f"{path}.issues[].path"),
                message=_required_text(issue_value.get("message"), f"{path}.issues[].message"),
                external_source_id=_optional_text(issue_value.get("external_source_id")),
            )
        )

    organizations = tuple(
        NormalizedOrganization(
            external_source_id=_required_text(
                organization.get("external_source_id"), f"{path}.organizations[].external_source_id"
            ),
            canonical_name=_required_text(
                organization.get("canonical_name"), f"{path}.organizations[].canonical_name"
            ),
            normalized_name=_required_text(
                organization.get("normalized_name"), f"{path}.organizations[].normalized_name"
            ),
            roles=_string_tuple(organization.get("roles"), f"{path}.organizations[].roles"),
            organization_type=_required_text(
                organization.get("organization_type"),
                f"{path}.organizations[].organization_type",
            ),
            registration_id=_optional_text(organization.get("registration_id")),
            country_code=_optional_text(organization.get("country_code")),
            address_text=_optional_text(organization.get("address_text")),
        )
        for organization in _objects(item.get("organizations"), f"{path}.organizations")
    )
    bids = tuple(
        NormalizedBid(
            external_source_id=_required_text(
                bid.get("external_source_id"), f"{path}.bids[].external_source_id"
            ),
            status=_required_text(bid.get("status"), f"{path}.bids[].status"),
            amount=_money(bid.get("amount"), f"{path}.bids[].amount"),
            submitted_at=_date(bid.get("submitted_at"), f"{path}.bids[].submitted_at"),
            bidder_ids=_string_tuple(bid.get("bidder_ids"), f"{path}.bids[].bidder_ids"),
        )
        for bid in _objects(item.get("bids"), f"{path}.bids")
    )
    awards = tuple(
        NormalizedAward(
            external_source_id=_required_text(
                award.get("external_source_id"), f"{path}.awards[].external_source_id"
            ),
            status=_required_text(award.get("status"), f"{path}.awards[].status"),
            title=_optional_text(award.get("title")),
            amount=_money(award.get("amount"), f"{path}.awards[].amount"),
            awarded_at=_date(award.get("awarded_at"), f"{path}.awards[].awarded_at"),
            supplier_ids=_string_tuple(award.get("supplier_ids"), f"{path}.awards[].supplier_ids"),
        )
        for award in _objects(item.get("awards"), f"{path}.awards")
    )
    contracts = tuple(
        NormalizedContract(
            external_source_id=_required_text(
                contract.get("external_source_id"), f"{path}.contracts[].external_source_id"
            ),
            award_ids=_string_tuple(contract.get("award_ids"), f"{path}.contracts[].award_ids"),
            title=_required_text(contract.get("title"), f"{path}.contracts[].title"),
            description=_optional_text(contract.get("description")),
            status=_required_text(contract.get("status"), f"{path}.contracts[].status"),
            amount=_money(contract.get("amount"), f"{path}.contracts[].amount"),
            signed_at=_date(contract.get("signed_at"), f"{path}.contracts[].signed_at"),
            execution_start_at=_date(
                contract.get("execution_start_at"), f"{path}.contracts[].execution_start_at"
            ),
            planned_completion_at=_date(
                contract.get("planned_completion_at"),
                f"{path}.contracts[].planned_completion_at",
            ),
            actual_completion_at=_date(
                contract.get("actual_completion_at"), f"{path}.contracts[].actual_completion_at"
            ),
            amendment_count=_optional_int(
                contract.get("amendment_count"), f"{path}.contracts[].amendment_count"
            ),
        )
        for contract in _objects(item.get("contracts"), f"{path}.contracts")
    )
    return NormalizedProcurement(
        external_source_id=_required_text(
            item.get("external_source_id"), f"{path}.external_source_id"
        ),
        title=_required_text(item.get("title"), f"{path}.title"),
        description=_optional_text(item.get("description")),
        status=_required_text(item.get("status"), f"{path}.status"),
        procurement_method=_optional_text(item.get("procurement_method")),
        sector=_required_text(item.get("sector"), f"{path}.sector"),
        country_code=_required_text(item.get("country_code"), f"{path}.country_code"),
        administrative_area=_optional_text(item.get("administrative_area")),
        locality=_optional_text(item.get("locality")),
        tender_start_at=_date(item.get("tender_start_at"), f"{path}.tender_start_at"),
        tender_end_at=_date(item.get("tender_end_at"), f"{path}.tender_end_at"),
        buyer_id=_optional_text(item.get("buyer_id")),
        organizations=organizations,
        bids=bids,
        awards=awards,
        contracts=contracts,
        provenance=Provenance(
            provider_key=_required_text(
                provenance_value.get("provider_key"), f"{path}.provenance.provider_key"
            ),
            source_url=_required_text(
                provenance_value.get("source_url"), f"{path}.provenance.source_url"
            ),
            external_source_id=_required_text(
                provenance_value.get("external_source_id"),
                f"{path}.provenance.external_source_id",
            ),
            retrieved_at=_required_date(
                provenance_value.get("retrieved_at"), f"{path}.provenance.retrieved_at"
            ),
            payload_hash=_required_text(
                provenance_value.get("payload_hash"), f"{path}.provenance.payload_hash"
            ),
            license_name=_optional_text(provenance_value.get("license_name")),
            package_version=_optional_text(provenance_value.get("package_version")),
            release_date=_date(
                provenance_value.get("release_date"), f"{path}.provenance.release_date"
            ),
            raw_record_type=_required_text(
                provenance_value.get("raw_record_type"),
                f"{path}.provenance.raw_record_type",
            ),
        ),
        issues=tuple(issues),
    )


def load_normalized_bundle(path: Path) -> tuple[NormalizedProcurement, ...]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    root = _object(payload, "$")
    if root.get("schema_version") != "1.0.0":
        raise ValueError("Normalized bundle schema_version must be 1.0.0")
    records = tuple(
        normalized_from_dict(record, f"$.records[{index}]")
        for index, record in enumerate(_objects(root.get("records"), "$.records"))
    )
    if not records:
        raise ValueError("Normalized bundle contains no records")
    return records
