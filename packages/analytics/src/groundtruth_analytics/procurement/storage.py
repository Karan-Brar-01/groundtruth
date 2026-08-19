"""Content-addressed raw storage and idempotent PostgreSQL persistence."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from groundtruth_analytics.identifiers import stable_provider_id
from groundtruth_analytics.procurement.models import (
    IngestionResult,
    NormalizedProcurement,
    RawProcurementRecord,
)


@dataclass(frozen=True, slots=True)
class RawWriteResult:
    created: int
    existing: int


class FilesystemRawRecordStore:
    """Preserves exact input records once using their SHA-256 content identity."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def write_all(self, records: tuple[RawProcurementRecord, ...]) -> RawWriteResult:
        created = 0
        existing = 0
        for record in records:
            provider_dir = self.root / "paraguay-dncp-ocds"
            provider_dir.mkdir(parents=True, exist_ok=True)
            path = provider_dir / f"{record.payload_hash}.json"
            if path.exists():
                existing += 1
                continue
            envelope = {
                "external_source_id": record.external_source_id,
                "record_type": record.record_type,
                "source_url": record.source_url,
                "retrieved_at": record.retrieved_at.isoformat(),
                "payload_hash": record.payload_hash,
                "package_metadata": record.package_metadata,
                "payload": record.payload,
            }
            temporary = path.with_suffix(".json.tmp")
            temporary.write_text(
                json.dumps(envelope, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            try:
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
            created += 1
        return RawWriteResult(created=created, existing=existing)


@dataclass(frozen=True, slots=True)
class DatabaseLoadResult:
    pipeline_run_id: str
    normalized_records: int
    raw_records: int
    skipped_relationships: int


class PostgreSQLProcurementStore:
    """Loads canonical records through a server-side Supabase PostgreSQL connection."""

    pipeline_name = "paraguay-ocds-ingestion"
    pipeline_version = "1.0.0"

    def __init__(self, database_url: str) -> None:
        if not database_url.strip():
            raise ValueError("DATABASE_URL is required for Supabase loading")
        self.database_url = database_url

    @classmethod
    def from_environment(cls, variable: str = "DATABASE_URL") -> PostgreSQLProcurementStore:
        database_url = os.environ.get(variable)
        if not database_url:
            raise ValueError(
                f"{variable} is not configured; use a server-side "
                "Supabase PostgreSQL connection string"
            )
        return cls(database_url)

    def load(self, result: IngestionResult) -> DatabaseLoadResult:
        try:
            import psycopg
        except ImportError as error:  # pragma: no cover - dependency installation failure
            raise RuntimeError(
                "Install analytics dependencies before loading PostgreSQL"
            ) from error

        run_id = uuid4()
        proposed_data_source_id = self._stable_id("data-source", "paraguay-dncp-ocds")
        skipped_relationships = 0
        with (
            psycopg.connect(self.database_url) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                """
                    insert into groundtruth.data_sources (
                        id, provider_key, display_name, source_url, country_code, provenance,
                        source_type, license_name, license_url, is_public
                    ) values (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, false)
                    on conflict (provider_key) do update set
                        display_name = excluded.display_name,
                        source_url = excluded.source_url,
                        country_code = excluded.country_code,
                        provenance = excluded.provenance,
                        license_name = excluded.license_name,
                        license_url = excluded.license_url
                    returning id
                    """,
                (
                    proposed_data_source_id,
                    "paraguay-dncp-ocds",
                    "Paraguay DNCP OCDS",
                    result.quality.source_url,
                    "PY",
                    self._json({"quality_report": result.quality.to_dict()}),
                    "procurement",
                    "CC BY 4.0",
                    "https://creativecommons.org/licenses/by/4.0/",
                ),
            )
            row = cursor.fetchone()
            if row is None:
                raise RuntimeError("Data-source upsert returned no identifier")
            data_source_id = UUID(str(row[0]))
            cursor.execute(
                """
                    insert into groundtruth.pipeline_runs (
                        id, data_source_id, pipeline_name, pipeline_version, status,
                        success_count, skip_count, error_count, warnings, metadata, finished_at
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, now())
                    """,
                (
                    run_id,
                    data_source_id,
                    self.pipeline_name,
                    self.pipeline_version,
                    "succeeded" if result.quality.rejected_records == 0 else "partial",
                    result.quality.accepted_records,
                    result.quality.rejected_records,
                    result.quality.error_count,
                    self._json(result.quality.issue_counts),
                    self._json({"source_url": result.quality.source_url}),
                ),
            )
            for outcome in result.outcomes:
                proposed_raw_id = self._raw_id(data_source_id, outcome.raw)
                raw_id = self._insert_raw(
                    cursor,
                    data_source_id,
                    run_id,
                    proposed_raw_id,
                    outcome.raw,
                )
                if outcome.accepted and outcome.normalized is not None:
                    skipped_relationships += self._upsert_normalized(
                        cursor,
                        data_source_id,
                        run_id,
                        raw_id,
                        outcome.normalized,
                    )
            if skipped_relationships:
                cursor.execute(
                    """
                        update groundtruth.pipeline_runs
                        set skip_count = skip_count + %s,
                            warnings = warnings || %s::jsonb
                        where id = %s
                        """,
                    (
                        skipped_relationships,
                        self._json({"database.relationships_skipped": skipped_relationships}),
                        run_id,
                    ),
                )
        return DatabaseLoadResult(
            pipeline_run_id=str(run_id),
            normalized_records=result.quality.accepted_records,
            raw_records=result.quality.input_records,
            skipped_relationships=skipped_relationships,
        )

    def _insert_raw(
        self,
        cursor: Any,
        data_source_id: UUID,
        run_id: UUID,
        raw_id: UUID,
        record: RawProcurementRecord,
    ) -> UUID:
        cursor.execute(
            """
            insert into raw.source_records (
                id, data_source_id, pipeline_run_id, external_source_id, record_type,
                source_url, retrieved_at, payload, payload_hash, provenance
            ) values (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s::jsonb)
            on conflict (data_source_id, record_type, external_source_id, payload_hash) do nothing
            returning id
            """,
            (
                raw_id,
                data_source_id,
                run_id,
                record.external_source_id,
                record.record_type,
                record.source_url,
                record.retrieved_at,
                self._json(record.payload),
                record.payload_hash,
                self._json({"package": record.package_metadata}),
            ),
        )
        row = cursor.fetchone()
        if row is not None:
            return UUID(str(row[0]))
        cursor.execute(
            """
            select id
            from raw.source_records
            where data_source_id = %s
              and record_type = %s
              and external_source_id = %s
              and payload_hash = %s
            """,
            (
                data_source_id,
                record.record_type,
                record.external_source_id,
                record.payload_hash,
            ),
        )
        existing = cursor.fetchone()
        if existing is None:
            raise RuntimeError("Raw record upsert returned no identifier")
        return UUID(str(existing[0]))

    def _upsert_normalized(
        self,
        cursor: Any,
        data_source_id: UUID,
        run_id: UUID,
        raw_id: UUID,
        record: NormalizedProcurement,
    ) -> int:
        provenance = self._json(asdict(record.provenance))
        project_id = self._stable_id("project", record.external_source_id)
        cursor.execute(
            """
            insert into groundtruth.projects (
                id, data_source_id, pipeline_run_id, source_record_id, external_source_id,
                name, description, country_code, administrative_area, locality, sector,
                project_status, is_synthetic, is_public, provenance
            ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, false, false, %s::jsonb)
            on conflict (data_source_id, external_source_id) do update set
                pipeline_run_id = excluded.pipeline_run_id,
                source_record_id = excluded.source_record_id,
                name = excluded.name,
                description = excluded.description,
                administrative_area = excluded.administrative_area,
                locality = excluded.locality,
                sector = excluded.sector,
                project_status = excluded.project_status,
                provenance = excluded.provenance
            """,
            (
                project_id,
                data_source_id,
                run_id,
                raw_id,
                record.external_source_id,
                record.title,
                record.description,
                record.country_code,
                record.administrative_area,
                record.locality,
                record.sector,
                record.status,
                provenance,
            ),
        )
        organization_ids: dict[str, UUID] = {}
        for organization in record.organizations:
            organization_id = self._stable_id("organization", organization.external_source_id)
            organization_ids[organization.external_source_id] = organization_id
            org_provenance = self._json(
                {"record": asdict(record.provenance), "roles": organization.roles}
            )
            cursor.execute(
                """
                insert into groundtruth.organizations (
                    id, data_source_id, pipeline_run_id, source_record_id, external_source_id,
                    canonical_name, normalized_name, organization_type, country_code,
                    registration_id, address_text, provenance
                ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                on conflict (data_source_id, external_source_id) do update set
                    pipeline_run_id = excluded.pipeline_run_id,
                    source_record_id = excluded.source_record_id,
                    canonical_name = excluded.canonical_name,
                    normalized_name = excluded.normalized_name,
                    organization_type = excluded.organization_type,
                    country_code = excluded.country_code,
                    registration_id = excluded.registration_id,
                    address_text = excluded.address_text,
                    provenance = excluded.provenance
                """,
                (
                    organization_id,
                    data_source_id,
                    run_id,
                    raw_id,
                    organization.external_source_id,
                    organization.canonical_name,
                    organization.normalized_name,
                    organization.organization_type,
                    organization.country_code,
                    organization.registration_id,
                    organization.address_text,
                    org_provenance,
                ),
            )
            cursor.execute(
                """
                insert into groundtruth.organization_aliases (
                    id, organization_id, pipeline_run_id, alias, normalized_alias,
                    confidence, resolution_method, evidence, requires_manual_review
                ) values (%s, %s, %s, %s, %s, 1, 'exact_normalization', %s::jsonb, false)
                on conflict (organization_id, normalized_alias) do update set
                    pipeline_run_id = excluded.pipeline_run_id,
                    alias = excluded.alias,
                    confidence = excluded.confidence,
                    resolution_method = excluded.resolution_method,
                    evidence = excluded.evidence
                """,
                (
                    self._stable_id("organization-alias", organization.external_source_id),
                    organization_id,
                    run_id,
                    organization.canonical_name,
                    organization.normalized_name,
                    self._json({"method": "case_diacritic_punctuation_whitespace"}),
                ),
            )

        contract_ids: dict[str, UUID] = {}
        award_to_contract: dict[str, UUID] = {}
        for contract in record.contracts:
            contract_id = self._stable_id(
                "contract", f"{record.external_source_id}:{contract.external_source_id}"
            )
            contract_ids[contract.external_source_id] = contract_id
            for award_id in contract.award_ids:
                award_to_contract[award_id] = contract_id
            cursor.execute(
                """
                insert into groundtruth.contracts (
                    id, project_id, data_source_id, pipeline_run_id, source_record_id,
                    issuing_organization_id, external_source_id, title, description,
                    procurement_method, contract_status, value_amount, currency,
                    tender_start_at, tender_end_at, signed_at, execution_start_at,
                    planned_completion_at, actual_completion_at, provenance
                ) values (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s::jsonb
                )
                on conflict (data_source_id, external_source_id) do update set
                    project_id = excluded.project_id,
                    pipeline_run_id = excluded.pipeline_run_id,
                    source_record_id = excluded.source_record_id,
                    issuing_organization_id = excluded.issuing_organization_id,
                    title = excluded.title,
                    description = excluded.description,
                    procurement_method = excluded.procurement_method,
                    contract_status = excluded.contract_status,
                    value_amount = excluded.value_amount,
                    currency = excluded.currency,
                    tender_start_at = excluded.tender_start_at,
                    tender_end_at = excluded.tender_end_at,
                    signed_at = excluded.signed_at,
                    execution_start_at = excluded.execution_start_at,
                    planned_completion_at = excluded.planned_completion_at,
                    actual_completion_at = excluded.actual_completion_at,
                    provenance = excluded.provenance
                """,
                (
                    contract_id,
                    project_id,
                    data_source_id,
                    run_id,
                    raw_id,
                    organization_ids.get(record.buyer_id or ""),
                    f"{record.external_source_id}:{contract.external_source_id}",
                    contract.title,
                    contract.description,
                    record.procurement_method,
                    contract.status,
                    contract.amount.amount if contract.amount else None,
                    contract.amount.currency if contract.amount else None,
                    record.tender_start_at,
                    record.tender_end_at,
                    contract.signed_at,
                    contract.execution_start_at,
                    contract.planned_completion_at,
                    contract.actual_completion_at,
                    provenance,
                ),
            )

        skipped = 0
        primary_contract_id = (
            next(iter(contract_ids.values()), None) if len(contract_ids) == 1 else None
        )
        for bid in record.bids:
            if primary_contract_id is None or not bid.bidder_ids:
                skipped += max(1, len(bid.bidder_ids))
                continue
            for bidder_id in bid.bidder_ids:
                bidder_uuid = organization_ids.get(bidder_id)
                if bidder_uuid is None:
                    skipped += 1
                    continue
                external_id = f"{record.external_source_id}:{bid.external_source_id}:{bidder_id}"
                cursor.execute(
                    """
                    insert into groundtruth.bids (
                        id, contract_id, bidder_organization_id, data_source_id, pipeline_run_id,
                        external_source_id, bid_status, amount, currency, submitted_at, provenance
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    on conflict (data_source_id, external_source_id) do update set
                        contract_id = excluded.contract_id,
                        bidder_organization_id = excluded.bidder_organization_id,
                        pipeline_run_id = excluded.pipeline_run_id,
                        bid_status = excluded.bid_status,
                        amount = excluded.amount,
                        currency = excluded.currency,
                        submitted_at = excluded.submitted_at,
                        provenance = excluded.provenance
                    """,
                    (
                        self._stable_id("bid", external_id),
                        primary_contract_id,
                        bidder_uuid,
                        data_source_id,
                        run_id,
                        external_id,
                        bid.status,
                        bid.amount.amount if bid.amount else None,
                        bid.amount.currency if bid.amount else None,
                        bid.submitted_at,
                        provenance,
                    ),
                )

        for award in record.awards:
            award_contract_id = (
                award_to_contract.get(award.external_source_id) or primary_contract_id
            )
            if award_contract_id is None or not award.supplier_ids:
                skipped += max(1, len(award.supplier_ids))
                continue
            for supplier_id in award.supplier_ids:
                supplier_uuid = organization_ids.get(supplier_id)
                if supplier_uuid is None:
                    skipped += 1
                    continue
                external_id = (
                    f"{record.external_source_id}:{award.external_source_id}:{supplier_id}"
                )
                cursor.execute(
                    """
                    insert into groundtruth.awards (
                        id, contract_id, supplier_organization_id, data_source_id, pipeline_run_id,
                        external_source_id, award_status, amount, currency, awarded_at, provenance
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    on conflict (data_source_id, external_source_id) do update set
                        contract_id = excluded.contract_id,
                        supplier_organization_id = excluded.supplier_organization_id,
                        pipeline_run_id = excluded.pipeline_run_id,
                        award_status = excluded.award_status,
                        amount = excluded.amount,
                        currency = excluded.currency,
                        awarded_at = excluded.awarded_at,
                        provenance = excluded.provenance
                    """,
                    (
                        self._stable_id("award", external_id),
                        award_contract_id,
                        supplier_uuid,
                        data_source_id,
                        run_id,
                        external_id,
                        award.status,
                        award.amount.amount if award.amount else None,
                        award.amount.currency if award.amount else None,
                        award.awarded_at,
                        provenance,
                    ),
                )
        return skipped

    @staticmethod
    def _stable_id(kind: str, external_source_id: str) -> UUID:
        return stable_provider_id(kind, external_source_id)

    @classmethod
    def _raw_id(cls, data_source_id: UUID, record: RawProcurementRecord) -> UUID:
        return uuid5(
            NAMESPACE_URL,
            ":".join(
                (
                    "groundtruth",
                    str(data_source_id),
                    record.record_type,
                    record.external_source_id,
                    record.payload_hash,
                )
            ),
        )

    @staticmethod
    def _json(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
