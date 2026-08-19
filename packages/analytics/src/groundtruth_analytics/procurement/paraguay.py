"""Defensive Paraguay DNCP OCDS provider implementation."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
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
    "₲": "PYG",
    "GS": "PYG",
    "G$": "PYG",
    "GUARANI": "PYG",
    "GUARANIES": "PYG",
    "PYG": "PYG",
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


def normalize_organization_name(value: str) -> str:
    """Apply exact comparison normalization only; this is not entity resolution."""

    return normalize_string(value)


class ParaguayOCDSProvider:
    """Maps DNCP's standard OCDS packages into canonical internal records."""

    provider_key = "paraguay-dncp-ocds"
    country_code = "PY"
    license_name = "CC BY 4.0"

    def extract(self, source: LoadedInput) -> Iterable[RawProcurementRecord]:
        for document in source.documents:
            yield from self._extract_document(document, source)

    def _extract_document(
        self, document: dict[str, JsonValue], source: LoadedInput
    ) -> Iterable[RawProcurementRecord]:
        package_metadata = {
            key: value
            for key, value in document.items()
            if key in {"uri", "version", "publishedDate", "publisher", "license", "extensions"}
        }
        records = _objects(document.get("records"))
        if records:
            for record in records:
                yield self._raw_record(record, "ocds-record", package_metadata, source)
            return

        releases = _objects(document.get("releases"))
        if releases:
            for release in releases:
                yield self._raw_record(release, "ocds-release", package_metadata, source)
            return

        record_type = "ocds-record" if "compiledRelease" in document else "ocds-release"
        yield self._raw_record(document, record_type, package_metadata, source)

    def _raw_record(
        self,
        payload: dict[str, JsonValue],
        record_type: str,
        package_metadata: dict[str, JsonValue],
        source: LoadedInput,
    ) -> RawProcurementRecord:
        release = self._select_release(payload)
        external_source_id = _text(release.get("ocid")) if release is not None else None
        external_source_id = external_source_id or _text(payload.get("ocid"))
        digest = _payload_hash(payload)
        return RawProcurementRecord(
            external_source_id=external_source_id or f"missing-ocid:{digest[:16]}",
            record_type=record_type,
            source_url=source.source_url,
            retrieved_at=source.retrieved_at,
            payload_hash=digest,
            payload=payload,
            package_metadata=package_metadata,
        )

    @staticmethod
    def _select_release(payload: Mapping[str, JsonValue]) -> dict[str, JsonValue] | None:
        compiled = _object(payload.get("compiledRelease"))
        if compiled is not None:
            return compiled
        releases = _objects(payload.get("releases"))
        if releases:
            return max(releases, key=lambda release: _text(release.get("date")) or "")
        if "ocid" in payload or "tender" in payload or "parties" in payload:
            return dict(payload)
        return None

    def normalize(self, record: RawProcurementRecord) -> NormalizationOutcome:
        issues: list[ValidationIssue] = []
        release = self._select_release(record.payload)
        if release is None:
            issues.append(
                self._issue(record, "error", "record.invalid", "$", "No OCDS release found")
            )
            return NormalizationOutcome(record, None, tuple(issues))

        ocid = _text(release.get("ocid")) or _text(record.payload.get("ocid"))
        if ocid is None:
            issues.append(
                self._issue(record, "error", "required.ocid", "$.ocid", "OCDS ocid is required")
            )
            return NormalizationOutcome(record, None, tuple(issues))

        tender = _object(release.get("tender"))
        planning = _object(release.get("planning")) or {}
        if tender is None:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.tender",
                    "$.tender",
                    "Tender object is absent",
                )
            )
            tender = {}

        title = _text(tender.get("title"))
        if title is None:
            title = _text(planning.get("rationale")) or f"Untitled procurement {ocid}"
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.title",
                    "$.tender.title",
                    "Tender title is absent; a deterministic placeholder was used",
                )
            )

        tender_period = _object(tender.get("tenderPeriod")) or {}
        tender_start = self._date(
            tender_period.get("startDate"), "$.tender.tenderPeriod.startDate", record, issues
        )
        tender_end = self._date(
            tender_period.get("endDate"), "$.tender.tenderPeriod.endDate", record, issues
        )
        if tender_start is not None and tender_end is not None and tender_end < tender_start:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "date.period_reversed",
                    "$.tender.tenderPeriod",
                    "Tender end date precedes its start date",
                )
            )
            tender_end = None

        organizations, organization_lookup = self._organizations(release, record, issues)
        buyer_reference = _object(release.get("buyer")) or _object(tender.get("procuringEntity"))
        buyer_id = self._organization_reference_id(buyer_reference)
        if buyer_reference is not None and buyer_id not in organization_lookup:
            generated = self._organization_from_reference(buyer_reference, ("buyer",))
            if generated is not None:
                organizations.append(generated)
                organization_lookup[generated.external_source_id] = generated
                buyer_id = generated.external_source_id

        administrative_area, locality = self._location(tender, buyer_reference)
        if administrative_area is None and locality is None:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.location",
                    "$.tender.items",
                    "No administrative area or locality was supplied",
                )
            )

        bids = self._bids(tender, release, record, organizations, organization_lookup, issues)
        awards = self._awards(release, record, organizations, organization_lookup, issues)
        contracts = self._contracts(release, record, issues)
        release_date = self._date(release.get("date"), "$.date", record, issues)
        package_version = _text(record.package_metadata.get("version"))
        license_name = _text(record.package_metadata.get("license")) or self.license_name

        normalized = NormalizedProcurement(
            external_source_id=ocid,
            title=title,
            description=_text(tender.get("description")),
            status=_text(tender.get("status")) or "unknown",
            procurement_method=_text(tender.get("procurementMethod")),
            sector=_text(tender.get("mainProcurementCategory")) or "unknown",
            country_code=self.country_code,
            administrative_area=administrative_area,
            locality=locality,
            tender_start_at=tender_start,
            tender_end_at=tender_end,
            buyer_id=buyer_id,
            organizations=tuple(sorted(organizations, key=lambda item: item.external_source_id)),
            bids=tuple(bids),
            awards=tuple(awards),
            contracts=tuple(contracts),
            provenance=Provenance(
                provider_key=self.provider_key,
                source_url=record.source_url,
                external_source_id=ocid,
                retrieved_at=record.retrieved_at,
                payload_hash=record.payload_hash,
                license_name=license_name,
                package_version=package_version,
                release_date=release_date,
                raw_record_type=record.record_type,
            ),
            issues=tuple(issues),
        )
        return NormalizationOutcome(record, normalized, tuple(issues))

    def validate(self, record: RawProcurementRecord) -> tuple[ValidationIssue, ...]:
        """Return the same structured findings used by normalization."""

        return self.normalize(record).issues

    def _organizations(
        self,
        release: Mapping[str, JsonValue],
        record: RawProcurementRecord,
        issues: list[ValidationIssue],
    ) -> tuple[list[NormalizedOrganization], dict[str, NormalizedOrganization]]:
        parties = _objects(release.get("parties"))
        if not parties:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.parties",
                    "$.parties",
                    "Parties are absent; referenced organizations will be recovered where possible",
                )
            )
        organizations: list[NormalizedOrganization] = []
        lookup: dict[str, NormalizedOrganization] = {}
        for index, party in enumerate(parties):
            roles = tuple(
                sorted(filter(None, (_text(role) for role in self._list(party.get("roles")))))
            )
            organization = self._organization_from_reference(party, roles)
            if organization is None:
                issues.append(
                    self._issue(
                        record,
                        "warning",
                        "organization.unusable",
                        f"$.parties[{index}]",
                        "Party has neither an identifier nor a name",
                    )
                )
                continue
            previous = lookup.get(organization.external_source_id)
            if previous is not None:
                issues.append(
                    self._issue(
                        record,
                        "warning",
                        "organization.duplicate_id",
                        f"$.parties[{index}].id",
                        "Duplicate party identifier was ignored",
                    )
                )
                continue
            organizations.append(organization)
            lookup[organization.external_source_id] = organization
        return organizations, lookup

    def _organization_from_reference(
        self, reference: Mapping[str, JsonValue], roles: tuple[str, ...]
    ) -> NormalizedOrganization | None:
        identifier = _object(reference.get("identifier")) or {}
        name = _text(reference.get("name")) or _text(identifier.get("legalName"))
        reference_id = self._organization_reference_id(reference)
        if reference_id is None and name is None:
            return None
        canonical_name = name or f"Unnamed organization {reference_id}"
        normalized_name = normalize_organization_name(canonical_name)
        external_source_id = reference_id or f"name:{normalized_name}"
        address = _object(reference.get("address"))
        country_code = self._country_code(address)
        role_set = set(roles)
        if role_set & {"buyer", "procuringEntity", "funder"}:
            organization_type = "government"
        elif role_set & {"supplier", "tenderer"}:
            organization_type = "company"
        else:
            organization_type = "other"
        return NormalizedOrganization(
            external_source_id=external_source_id,
            canonical_name=canonical_name,
            normalized_name=normalized_name,
            roles=tuple(sorted(role_set)),
            organization_type=organization_type,
            registration_id=_text(identifier.get("id")),
            country_code=country_code,
            address_text=self._address_text(address),
        )

    @staticmethod
    def _organization_reference_id(reference: Mapping[str, JsonValue] | None) -> str | None:
        if reference is None:
            return None
        direct_id = _text(reference.get("id"))
        if direct_id is not None:
            return direct_id
        identifier = _object(reference.get("identifier")) or {}
        identifier_id = _text(identifier.get("id"))
        scheme = _text(identifier.get("scheme"))
        if identifier_id is not None:
            return f"{scheme}:{identifier_id}" if scheme else identifier_id
        name = _text(reference.get("name"))
        return f"name:{normalize_organization_name(name)}" if name else None

    def _bids(
        self,
        tender: Mapping[str, JsonValue],
        release: Mapping[str, JsonValue],
        record: RawProcurementRecord,
        organizations: list[NormalizedOrganization],
        lookup: dict[str, NormalizedOrganization],
        issues: list[ValidationIssue],
    ) -> list[NormalizedBid]:
        bids_object = _object(release.get("bids"))
        details = _objects(bids_object.get("details")) if bids_object is not None else []
        if bids_object is None:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.bids",
                    "$.bids",
                    "Bid details are absent",
                )
            )
        bids: list[NormalizedBid] = []
        for index, bid in enumerate(details):
            bid_id = _text(bid.get("id")) or f"{record.external_source_id}:bid:{index}"
            tenderers = _objects(bid.get("tenderers"))
            bidder_ids = self._ensure_references(tenderers, ("tenderer",), organizations, lookup)
            bids.append(
                NormalizedBid(
                    external_source_id=bid_id,
                    status=_text(bid.get("status")) or "unknown",
                    amount=self._money(
                        bid.get("value"), f"$.bids.details[{index}].value", record, issues
                    ),
                    submitted_at=self._date(
                        bid.get("date"), f"$.bids.details[{index}].date", record, issues
                    ),
                    bidder_ids=bidder_ids,
                )
            )
        if not details:
            tenderers = _objects(tender.get("tenderers"))
            self._ensure_references(tenderers, ("tenderer",), organizations, lookup)
        return bids

    def _awards(
        self,
        release: Mapping[str, JsonValue],
        record: RawProcurementRecord,
        organizations: list[NormalizedOrganization],
        lookup: dict[str, NormalizedOrganization],
        issues: list[ValidationIssue],
    ) -> list[NormalizedAward]:
        award_objects = _objects(release.get("awards"))
        if not award_objects:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.awards",
                    "$.awards",
                    "Awards are absent",
                )
            )
        awards: list[NormalizedAward] = []
        for index, award in enumerate(award_objects):
            award_id = _text(award.get("id")) or f"{record.external_source_id}:award:{index}"
            suppliers = _objects(award.get("suppliers"))
            supplier_ids = self._ensure_references(suppliers, ("supplier",), organizations, lookup)
            awards.append(
                NormalizedAward(
                    external_source_id=award_id,
                    status=_text(award.get("status")) or "unknown",
                    title=_text(award.get("title")),
                    amount=self._money(
                        award.get("value"), f"$.awards[{index}].value", record, issues
                    ),
                    awarded_at=self._date(
                        award.get("date"), f"$.awards[{index}].date", record, issues
                    ),
                    supplier_ids=supplier_ids,
                )
            )
        return awards

    def _contracts(
        self,
        release: Mapping[str, JsonValue],
        record: RawProcurementRecord,
        issues: list[ValidationIssue],
    ) -> list[NormalizedContract]:
        contract_objects = _objects(release.get("contracts"))
        if not contract_objects:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "missing.optional.contracts",
                    "$.contracts",
                    "Contracts are absent",
                )
            )
        contracts: list[NormalizedContract] = []
        for index, contract in enumerate(contract_objects):
            contract_id = (
                _text(contract.get("id")) or f"{record.external_source_id}:contract:{index}"
            )
            period = _object(contract.get("period")) or {}
            implementation = _object(contract.get("implementation")) or {}
            implementation_period = _object(implementation.get("period")) or {}
            award_id = _text(contract.get("awardID"))
            amendments = contract.get("amendments")
            amendment_count = len(amendments) if isinstance(amendments, list) else None
            contracts.append(
                NormalizedContract(
                    external_source_id=contract_id,
                    award_ids=(award_id,) if award_id else (),
                    title=_text(contract.get("title")) or f"Contract {contract_id}",
                    description=_text(contract.get("description")),
                    status=_text(contract.get("status")) or "unknown",
                    amount=self._money(
                        contract.get("value"), f"$.contracts[{index}].value", record, issues
                    ),
                    signed_at=self._date(
                        contract.get("dateSigned"),
                        f"$.contracts[{index}].dateSigned",
                        record,
                        issues,
                    ),
                    execution_start_at=self._date(
                        period.get("startDate"),
                        f"$.contracts[{index}].period.startDate",
                        record,
                        issues,
                    ),
                    planned_completion_at=self._date(
                        period.get("endDate"),
                        f"$.contracts[{index}].period.endDate",
                        record,
                        issues,
                    ),
                    actual_completion_at=self._date(
                        implementation_period.get("endDate"),
                        f"$.contracts[{index}].implementation.period.endDate",
                        record,
                        issues,
                    ),
                    amendment_count=amendment_count,
                )
            )
        return contracts

    def _ensure_references(
        self,
        references: Iterable[Mapping[str, JsonValue]],
        roles: tuple[str, ...],
        organizations: list[NormalizedOrganization],
        lookup: dict[str, NormalizedOrganization],
    ) -> tuple[str, ...]:
        ids: list[str] = []
        for reference in references:
            reference_id = self._organization_reference_id(reference)
            if reference_id is None:
                continue
            if reference_id not in lookup:
                organization = self._organization_from_reference(reference, roles)
                if organization is not None:
                    organizations.append(organization)
                    lookup[organization.external_source_id] = organization
            ids.append(reference_id)
        return tuple(dict.fromkeys(ids))

    def _money(
        self,
        value: object,
        path: str,
        record: RawProcurementRecord,
        issues: list[ValidationIssue],
    ) -> Money | None:
        money = _object(value)
        if money is None:
            return None
        raw_amount = money.get("amount")
        if raw_amount is None:
            return None
        amount = self._decimal(raw_amount)
        if amount is None or amount < 0:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "money.invalid_amount",
                    f"{path}.amount",
                    "Amount could not be normalized to a non-negative decimal",
                )
            )
            return None
        currency = self._currency(money.get("currency"))
        if money.get("currency") is not None and currency is None:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "money.invalid_currency",
                    f"{path}.currency",
                    "Currency must be an ISO 4217 code or a supported Paraguay alias",
                )
            )
        return Money(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), currency)

    @staticmethod
    def _decimal(value: object) -> Decimal | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, int | float | Decimal):
            try:
                return Decimal(str(value))
            except InvalidOperation:
                return None
        text = _text(value)
        if text is None:
            return None
        cleaned = re.sub(r"[^0-9,.-]", "", text)
        if cleaned.count("-") > 1 or ("-" in cleaned and not cleaned.startswith("-")):
            return None
        sign = "-" if cleaned.startswith("-") else ""
        cleaned = cleaned.lstrip("-")
        if "," in cleaned and "." in cleaned:
            decimal_separator = "," if cleaned.rfind(",") > cleaned.rfind(".") else "."
            thousands_separator = "." if decimal_separator == "," else ","
            cleaned = cleaned.replace(thousands_separator, "").replace(decimal_separator, ".")
        elif "," in cleaned:
            parts = cleaned.split(",")
            cleaned = (
                "".join(parts) if all(len(part) == 3 for part in parts[1:]) else ".".join(parts)
            )
        elif cleaned.count(".") > 1:
            parts = cleaned.split(".")
            cleaned = "".join(parts) if all(len(part) == 3 for part in parts[1:]) else cleaned
        elif "." in cleaned:
            whole, fraction = cleaned.split(".", maxsplit=1)
            if len(fraction) == 3:
                cleaned = whole + fraction
        try:
            return Decimal(sign + cleaned)
        except InvalidOperation:
            return None

    @staticmethod
    def _currency(value: object) -> str | None:
        text = _text(value)
        if text is None:
            return None
        normalized = unicodedata.normalize("NFKD", text).upper().strip().replace(".", "")
        normalized = " ".join(normalized.split())
        alias = _CURRENCY_ALIASES.get(normalized)
        if alias is not None:
            return alias
        return normalized if _ISO_CURRENCY.fullmatch(normalized) else None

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
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            issues.append(
                self._issue(
                    record,
                    "warning",
                    "date.invalid",
                    path,
                    "Date is not valid ISO 8601",
                )
            )
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
            issues.append(
                self._issue(
                    record,
                    "info",
                    "date.assumed_utc",
                    path,
                    "Timezone was absent and UTC was assumed",
                )
            )
        return parsed.astimezone(UTC)

    @staticmethod
    def _list(value: object) -> list[object]:
        return cast(list[object], value) if isinstance(value, list) else []

    @staticmethod
    def _country_code(address: Mapping[str, JsonValue] | None) -> str | None:
        if address is None:
            return None
        country = _object(address.get("countryName"))
        code = (
            _text(country.get("code")) if country is not None else _text(address.get("countryName"))
        )
        return code.upper() if code is not None and len(code) == 2 else None

    @staticmethod
    def _address_text(address: Mapping[str, JsonValue] | None) -> str | None:
        if address is None:
            return None
        fields = (
            "streetAddress",
            "locality",
            "region",
            "postalCode",
            "countryName",
        )
        values = [_text(address.get(field)) for field in fields]
        joined = ", ".join(value for value in values if value is not None)
        return joined or None

    @staticmethod
    def _location(
        tender: Mapping[str, JsonValue], buyer: Mapping[str, JsonValue] | None
    ) -> tuple[str | None, str | None]:
        addresses: list[dict[str, JsonValue]] = []
        for item in _objects(tender.get("items")):
            addresses.extend(_objects(item.get("deliveryAddresses")))
            single = _object(item.get("deliveryAddress"))
            if single is not None:
                addresses.append(single)
        buyer_address = _object(buyer.get("address")) if buyer is not None else None
        if buyer_address is not None:
            addresses.append(buyer_address)
        for address in addresses:
            administrative_area = _text(address.get("region"))
            locality = _text(address.get("locality"))
            if administrative_area is not None or locality is not None:
                return administrative_area, locality
        return None, None

    @staticmethod
    def _issue(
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
