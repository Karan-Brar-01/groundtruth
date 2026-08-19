from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from groundtruth_analytics.procurement.input import LoadedInput, ProcurementInputAdapter
from groundtruth_analytics.procurement.models import JsonValue, normalized_to_dict
from groundtruth_analytics.procurement.paraguay import (
    ParaguayOCDSProvider,
    normalize_organization_name,
)
from groundtruth_analytics.procurement.pipeline import run_ingestion
from groundtruth_analytics.procurement.storage import FilesystemRawRecordStore


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _fixture() -> Path:
    return _repository_root() / "fixtures/procurement/paraguay-ocds-small.json"


def test_small_local_fixture_normalizes_without_network() -> None:
    source = ProcurementInputAdapter(str(_fixture())).load()
    result = run_ingestion(ParaguayOCDSProvider(), source)

    assert result.quality.input_records == 2
    assert result.quality.accepted_records == 2
    assert result.quality.rejected_records == 0
    assert result.quality.missing_optional_fields["parties"] == 1

    complete = result.normalized_records[0]
    assert complete.external_source_id == "ocds-03ad3f-fixture-001"
    assert complete.country_code == "PY"
    assert complete.organizations[1].normalized_name == "CONSTRUCTORA NANDUTI S A"
    assert complete.awards[0].amount is not None
    assert str(complete.awards[0].amount.amount) == "1234567890.00"
    assert complete.awards[0].amount.currency == "PYG"
    assert complete.contracts[0].signed_at == datetime(2025, 1, 14, tzinfo=UTC)

    serialized = normalized_to_dict(complete)
    assert "tender" not in serialized
    assert "compiledRelease" not in serialized


def test_incomplete_record_uses_deterministic_fallbacks() -> None:
    result = run_ingestion(ParaguayOCDSProvider(), ProcurementInputAdapter(str(_fixture())).load())
    incomplete = result.normalized_records[1]

    assert incomplete.title == "Untitled procurement ocds-03ad3f-fixture-002"
    assert incomplete.organizations == ()
    assert incomplete.bids == ()
    assert incomplete.awards == ()
    assert incomplete.contracts == ()
    assert {issue.code for issue in incomplete.issues} >= {
        "missing.optional.title",
        "missing.optional.parties",
        "missing.optional.bids",
        "missing.optional.awards",
        "missing.optional.contracts",
    }


def test_missing_ocid_is_rejected_without_crashing() -> None:
    document: dict[str, JsonValue] = {
        "tender": {"title": "No process identifier"},
    }
    source = LoadedInput((document,), "fixture://missing-ocid", datetime(2025, 1, 1, tzinfo=UTC))
    result = run_ingestion(ParaguayOCDSProvider(), source)

    assert result.quality.accepted_records == 0
    assert result.quality.rejected_records == 1
    assert result.quality.issue_counts["required.ocid"] == 1
    assert result.normalized_records == ()


def test_record_level_ocid_recovers_incomplete_compiled_release() -> None:
    document: dict[str, JsonValue] = {
        "ocid": "ocds-03ad3f-record-fallback",
        "compiledRelease": {"tender": {"title": "Record-level identifier fallback"}},
    }
    source = LoadedInput((document,), "fixture://record-ocid", datetime(2025, 1, 1, tzinfo=UTC))
    provider = ParaguayOCDSProvider()
    raw = tuple(provider.extract(source))[0]
    result = run_ingestion(provider, source)

    assert result.quality.accepted_records == 1
    assert result.normalized_records[0].external_source_id == document["ocid"]
    assert provider.validate(raw) == provider.normalize(raw).issues


def test_malformed_money_and_dates_become_quality_findings() -> None:
    document: dict[str, JsonValue] = {
        "ocid": "ocds-03ad3f-malformed",
        "date": "not-a-date",
        "tender": {
            "title": "Malformed optional values",
            "tenderPeriod": {"startDate": "yesterday", "endDate": "2025-02-01"},
        },
        "awards": [
            {
                "id": "award-malformed",
                "date": "never",
                "value": {"amount": "not money", "currency": "guaranies"},
            }
        ],
    }
    source = LoadedInput((document,), "fixture://malformed", datetime(2025, 1, 1, tzinfo=UTC))
    result = run_ingestion(ParaguayOCDSProvider(), source)

    assert result.quality.accepted_records == 1
    assert result.quality.issue_counts["date.invalid"] == 3
    assert result.quality.issue_counts["money.invalid_amount"] == 1
    assert result.normalized_records[0].awards[0].amount is None


def test_raw_filesystem_storage_is_content_idempotent(tmp_path: Path) -> None:
    result = run_ingestion(ParaguayOCDSProvider(), ProcurementInputAdapter(str(_fixture())).load())
    records = tuple(outcome.raw for outcome in result.outcomes)
    store = FilesystemRawRecordStore(tmp_path)

    first = store.write_all(records)
    second = store.write_all(records)

    assert first.created == 2
    assert first.existing == 0
    assert second.created == 0
    assert second.existing == 2
    written = sorted((tmp_path / "paraguay-dncp-ocds").glob("*.json"))
    assert len(written) == 2
    envelope = json.loads(written[0].read_text(encoding="utf-8"))
    assert envelope["payload_hash"] == written[0].stem
    assert "payload" in envelope


def test_zip_input_adapter_reads_json_members(tmp_path: Path) -> None:
    archive_path = tmp_path / "bulk.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("package.json", _fixture().read_bytes())

    source = ProcurementInputAdapter(str(archive_path)).load()

    assert len(source.documents) == 1
    assert source.source_url.endswith("bulk.zip")


def test_exact_name_normalization_is_not_fuzzy_matching() -> None:
    assert normalize_organization_name("  Constructora Ñandutí, S.A. ") == (
        "CONSTRUCTORA NANDUTI S A"
    )
    assert normalize_organization_name("Constructora Nanduti Uno") != normalize_organization_name(
        "Constructora Nanduti Dos"
    )
