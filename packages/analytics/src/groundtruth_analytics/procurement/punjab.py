"""Defensive Punjab GePNIC e-Procurement provider implementation.

Parses tender notices and award outcomes from the Government of Punjab
e-Procurement portal (https://eproc.punjab.gov.in/nicgep/app).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import cast

from groundtruth_analytics.normalization import normalize_string
from groundtruth_analytics.procurement.input import LoadedInput
from groundtruth_analytics.procurement.models import (
    IssueSeverity,
    JsonValue,
    Money,
    NormalizationOutcome,
    NormalizedAward,
    NormalizedBid,
    NormalizedContract,
    NormalizedOrganization,
    NormalizedProcurement,
    Provenance,
    RawProcurementRecord,
    ValidationIssue,
)

_CURRENCY_ALIASES = {
    "₹": "INR",
    "RS": "INR",
    "RS.": "INR",
    "INR": "INR",
    "$": "USD",
    "US$": "USD",
    "USD": "USD",
}
_ISO_CURRENCY = re.compile(r"^[A-Z]{3}$")


def _object(value: object) -> dict[str, JsonValue] | None:
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return cast(dict[str, JsonValue], value)
    return None


def _objects(value: object) -> list[dict[str, JsonValue]]:
    if not isinstance(value, list):
        return []
    return [item for item in (_object(entry) for entry in value) if item is not None]


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _canonical_json(payload: Mapping[str, JsonValue]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _payload_hash(payload: Mapping[str, JsonValue]) -> str:
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


class PunjabEprocProvider:
    """Maps Punjab NIC-GePNIC procurement records into canonical internal models."""

    provider_key = "punjab-eproc-gepnic"
    country_code = "IN"
    default_portal = "https://eproc.punjab.gov.in/nicgep/app"
    license_name = "Open Government Data (OGD) India / Government of Punjab"

    def extract(self, source: LoadedInput) -> Iterable[RawProcurementRecord]:
        for document in source.documents:
            yield from self._extract_document(document, source)

    def _extract_document(
        self, document: dict[str, JsonValue], source: LoadedInput
    ) -> Iterable[RawProcurementRecord]:
        package_metadata = {
            key: value
            for key, value in document.items()
            if key in {"portal", "state", "country", "publishedDate", "publisher", "license"}
        }

        tenders = _objects(document.get("tenders"))
        if tenders:
            for tender in tenders:
                yield self._raw_record(tender, "gepnic-tender", package_metadata, source)
            return

        records = _objects(document.get("records"))
        if records:
            for record in records:
                yield self._raw_record(record, "gepnic-record", package_metadata, source)
            return

        yield self._raw_record(document, "gepnic-tender", package_metadata, source)

    def _raw_record(
        self,
        payload: dict[str, JsonValue],
        record_type: str,
        package_metadata: dict[str, JsonValue],
        source: LoadedInput,
    ) -> RawProcurementRecord:
        tender_id = _text(payload.get("tenderId")) or _text(payload.get("tenderReferenceNumber"))
        tender_id = tender_id or _text(payload.get("ocid"))
        digest = _payload_hash(payload)
        return RawProcurementRecord(
            external_source_id=tender_id or f"missing-id:{digest[:16]}",
            record_type=record_type,
            source_url=source.source_url or self.default_portal,
            retrieved_at=source.retrieved_at,
            payload_hash=digest,
            payload=payload,
            package_metadata=package_metadata,
        )

    def validate(self, record: RawProcurementRecord) -> tuple[ValidationIssue, ...]:
        issues: list[ValidationIssue] = []
        payload = record.payload

        tender_id = _text(payload.get("tenderId")) or _text(payload.get("tenderReferenceNumber"))
        if tender_id is None and not _text(payload.get("ocid")):
            issues.append(
                self._issue(
                    record,
                    "error",
                    "required.tender_id",
                    "$.tenderId",
                    "Punjab tender requires tenderId or tenderReferenceNumber",
                )
            )

        title = _text(payload.get("tenderTitle")) or _text(payload.get("title"))
        if title is None:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.title",
                    "$.tenderTitle",
                    "Tender title is absent",
                )
            )

        return tuple(issues)

    def normalize(self, record: RawProcurementRecord) -> NormalizationOutcome:
        issues: list[ValidationIssue] = []
        payload = record.payload

        tender_id = _text(payload.get("tenderId")) or _text(payload.get("tenderReferenceNumber"))
        tender_id = tender_id or _text(payload.get("ocid"))
        if tender_id is None:
            issues.append(
                self._issue(
                    record,
                    "error",
                    "required.tender_id",
                    "$.tenderId",
                    "Punjab tender requires tenderId or tenderReferenceNumber",
                )
            )
            return NormalizationOutcome(record, None, tuple(issues))

        title = _text(payload.get("tenderTitle")) or _text(payload.get("title"))
        if title is None:
            title = f"Punjab tender {tender_id}"
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.title",
                    "$.tenderTitle",
                    "Tender title is absent; a deterministic placeholder was used",
                )
            )

        dates = _object(payload.get("tenderDates")) or {}
        tender_start = self._date(
            dates.get("publishingDate") or dates.get("bidSubmissionStartDate"),
            "$.tenderDates.publishingDate",
            record,
            issues,
        )
        tender_end = self._date(
            dates.get("bidSubmissionEndDate"),
            "$.tenderDates.bidSubmissionEndDate",
            record,
            issues,
        )
        if tender_start is not None and tender_end is not None and tender_end < tender_start:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "date.period_reversed",
                    "$.tenderDates",
                    "Tender end date precedes its start date",
                )
            )
            tender_end = None

        organizations: list[NormalizedOrganization] = []
        org_chain = _text(payload.get("organisationChain"))
        buyer_org: NormalizedOrganization | None = None
        if org_chain:
            parts = [part.strip() for part in org_chain.split("||") if part.strip()]
            canonical_buyer = parts[0] if parts else "Government of Punjab"
            digest = hashlib.sha256(canonical_buyer.encode("utf-8")).hexdigest()[:12]
            buyer_id = f"punjab-dept-{digest}"
            buyer_org = NormalizedOrganization(
                external_source_id=buyer_id,
                canonical_name=canonical_buyer,
                normalized_name=normalize_string(canonical_buyer),
                roles=("buyer", "procuringEntity"),
                organization_type="government",
                registration_id=None,
                country_code="IN",
                address_text=org_chain,
            )
            organizations.append(buyer_org)

        location = _object(payload.get("location")) or {}
        district = _text(location.get("district"))
        locality = _text(location.get("pincode")) or _text(location.get("city"))

        if district is None and org_chain:
            for known_district in (
                "Ludhiana", "Amritsar", "Jalandhar", "Patiala", "Bathinda",
                "SAS Nagar", "Mohali", "Gurdaspur", "Hoshiarpur", "Firozpur",
                "Sangrur", "Faridkot", "Mansa", "Rupnagar", "Pathankot",
            ):
                if known_district.lower() in org_chain.lower():
                    district = "SAS Nagar" if known_district == "Mohali" else known_district
                    break

        bids = self._bids(payload, record, organizations, issues)
        awards = self._awards(payload, record, organizations, issues)
        contracts = self._contracts(payload, record, issues)

        cost_obj = _object(payload.get("estimatedCost"))
        if cost_obj:
            curr_code = self._currency(
                cost_obj.get("currency"), "$.estimatedCost.currency", record, issues
            )
            if curr_code:
                pass

        category = _text(payload.get("tenderCategory")) or "Works"
        sub_category = _text(payload.get("subCategory"))

        normalized = NormalizedProcurement(
            external_source_id=tender_id,
            title=title,
            description=sub_category or _text(payload.get("description")),
            status=_text(payload.get("status")) or "active",
            procurement_method=_text(payload.get("contractType")),
            sector=category.lower(),
            country_code=self.country_code,
            administrative_area=district or "Punjab",
            locality=locality,
            tender_start_at=tender_start,
            tender_end_at=tender_end,
            buyer_id=buyer_org.external_source_id if buyer_org else None,
            organizations=tuple(organizations),
            bids=tuple(bids),
            awards=tuple(awards),
            contracts=tuple(contracts),
            provenance=Provenance(
                provider_key=self.provider_key,
                source_url=record.source_url,
                external_source_id=record.external_source_id,
                retrieved_at=record.retrieved_at,
                payload_hash=record.payload_hash,
                license_name=self.license_name,
                package_version=_text(record.package_metadata.get("version")),
                release_date=tender_start,
                raw_record_type=record.record_type,
            ),
            issues=tuple(issues),
        )

        return NormalizationOutcome(record, normalized, tuple(issues))

    def _bids(
        self,
        payload: dict[str, JsonValue],
        record: RawProcurementRecord,
        organizations: list[NormalizedOrganization],
        issues: list[ValidationIssue],
    ) -> list[NormalizedBid]:
        raw_bids = _objects(payload.get("bids"))
        normalized_bids: list[NormalizedBid] = []
        for index, raw_bid in enumerate(raw_bids):
            bid_id = _text(raw_bid.get("bidId")) or f"bid-{index + 1}"
            bidder = _object(raw_bid.get("bidder"))
            bidder_ids: list[str] = []
            if bidder:
                bidder_id = _text(bidder.get("id")) or f"bidder-{index + 1}"
                name = _text(bidder.get("name")) or f"Bidder {bidder_id}"
                bidder_ids.append(bidder_id)
                if not any(org.external_source_id == bidder_id for org in organizations):
                    organizations.append(
                        NormalizedOrganization(
                            external_source_id=bidder_id,
                            canonical_name=name,
                            normalized_name=normalize_string(name),
                            roles=("tenderer",),
                            organization_type="company",
                            registration_id=_text(bidder.get("registrationNumber")),
                            country_code="IN",
                            address_text=_text(bidder.get("address")),
                        )
                    )
            amount = self._money(
                raw_bid.get("quotedAmount"),
                f"$.bids[{index}].quotedAmount",
                record,
                issues,
            )
            submitted_at = self._date(
                raw_bid.get("submittedAt"),
                f"$.bids[{index}].submittedAt",
                record,
                issues,
            )
            normalized_bids.append(
                NormalizedBid(
                    external_source_id=bid_id,
                    status=_text(raw_bid.get("status")) or "submitted",
                    amount=amount,
                    submitted_at=submitted_at,
                    bidder_ids=tuple(bidder_ids),
                )
            )
        return normalized_bids

    def _awards(
        self,
        payload: dict[str, JsonValue],
        record: RawProcurementRecord,
        organizations: list[NormalizedOrganization],
        issues: list[ValidationIssue],
    ) -> list[NormalizedAward]:
        award_val = payload.get("award")
        raw_awards: list[dict[str, JsonValue]] = []
        if isinstance(award_val, list):
            raw_awards = _objects(award_val)
        else:
            single_award = _object(award_val)
            if single_award is not None:
                raw_awards = [single_award]
        normalized_awards: list[NormalizedAward] = []
        for index, raw_award in enumerate(raw_awards):
            if not raw_award:
                continue
            award_id = _text(raw_award.get("awardId")) or f"award-{index + 1}"
            supplier_id = _text(raw_award.get("awardedTo"))
            supplier_name = _text(raw_award.get("supplierName"))
            supplier_ids = (supplier_id,) if supplier_id else ()
            known_supplier = any(
                org.external_source_id == supplier_id for org in organizations
            )
            if supplier_id and supplier_name and not known_supplier:
                organizations.append(
                    NormalizedOrganization(
                        external_source_id=supplier_id,
                        canonical_name=supplier_name,
                        normalized_name=normalize_string(supplier_name),
                        roles=("supplier",),
                        organization_type="company",
                        registration_id=None,
                        country_code="IN",
                        address_text=None,
                    )
                )
            amount = self._money(
                raw_award.get("contractAmount"),
                "$.award.contractAmount",
                record,
                issues,
            )
            awarded_at = self._date(
                raw_award.get("awardDate"),
                "$.award.awardDate",
                record,
                issues,
            )
            normalized_awards.append(
                NormalizedAward(
                    external_source_id=award_id,
                    status="active",
                    title=_text(raw_award.get("title")),
                    amount=amount,
                    awarded_at=awarded_at,
                    supplier_ids=supplier_ids,
                )
            )
        return normalized_awards

    def _contracts(
        self,
        payload: dict[str, JsonValue],
        record: RawProcurementRecord,
        issues: list[ValidationIssue],
    ) -> list[NormalizedContract]:
        contract_val = payload.get("contract")
        raw_contracts: list[dict[str, JsonValue]] = []
        if isinstance(contract_val, list):
            raw_contracts = _objects(contract_val)
        else:
            single_contract = _object(contract_val)
            if single_contract is not None:
                raw_contracts = [single_contract]
        normalized_contracts: list[NormalizedContract] = []
        for index, raw_contract in enumerate(raw_contracts):
            if not raw_contract:
                continue
            contract_id = _text(raw_contract.get("contractId")) or f"contract-{index + 1}"
            period = _object(raw_contract.get("period")) or {}
            start_date = self._date(
                period.get("startDate"),
                "$.contract.period.startDate",
                record,
                issues,
            )
            end_date = self._date(
                period.get("endDate"),
                "$.contract.period.endDate",
                record,
                issues,
            )
            normalized_contracts.append(
                NormalizedContract(
                    external_source_id=contract_id,
                    award_ids=(),
                    title=_text(raw_contract.get("title")) or "Awarded Contract",
                    description=_text(raw_contract.get("workOrderNumber")),
                    status=_text(raw_contract.get("status")) or "active",
                    amount=None,
                    signed_at=start_date,
                    execution_start_at=start_date,
                    planned_completion_at=end_date,
                    actual_completion_at=None,
                    amendment_count=0,
                )
            )
        return normalized_contracts

    def _issue(
        self,
        record: RawProcurementRecord,
        severity: IssueSeverity,
        code: str,
        path: str,
        message: str,
    ) -> ValidationIssue:
        return ValidationIssue(
            severity=severity,
            code=code,
            path=path,
            message=message,
            external_source_id=record.external_source_id,
        )

    def _currency(
        self,
        value: object,
        path: str,
        record: RawProcurementRecord,
        issues: list[ValidationIssue],
    ) -> str | None:
        text = _text(value)
        if text is None:
            return None
        upper = text.upper()
        aliased = _CURRENCY_ALIASES.get(upper) or _CURRENCY_ALIASES.get(text)
        if aliased is not None:
            return aliased
        if _ISO_CURRENCY.match(upper):
            return upper
        issues.append(
            self._issue(
                record,
                "warning",
                "currency.unrecognized",
                path,
                f"Unrecognized currency {text!r}; defaulting to INR",
            )
        )
        return "INR"

    def _money(
        self,
        value: object,
        path: str,
        record: RawProcurementRecord,
        issues: list[ValidationIssue],
    ) -> Money | None:
        obj = _object(value)
        if obj is None:
            return None
        currency = self._currency(obj.get("currency"), f"{path}.currency", record, issues) or "INR"
        raw_amount = obj.get("amount")
        if raw_amount is None:
            return None
        try:
            if isinstance(raw_amount, (int, float)):
                amount = Decimal(str(raw_amount))
            elif isinstance(raw_amount, str):
                amount = Decimal(raw_amount.replace(",", "").strip())
            else:
                return None
            quantized = amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            return Money(amount=quantized, currency=currency)
        except (InvalidOperation, ValueError):
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "amount.invalid",
                    f"{path}.amount",
                    f"Could not parse amount: {raw_amount!r}",
                )
            )
            return None

    def _date(
        self,
        value: object,
        path: str,
        record: RawProcurementRecord,
        issues: list[ValidationIssue],
    ) -> datetime | None:
        text = _text(value)
        if text is None:
            return None
        try:
            parsed = datetime.fromisoformat(text)
            return (
                parsed.astimezone(UTC)
                if parsed.tzinfo is not None
                else parsed.replace(tzinfo=UTC)
            )
        except ValueError:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "date.invalid",
                    path,
                    f"Invalid ISO 8601 date: {text!r}",
                )
            )
            return None
