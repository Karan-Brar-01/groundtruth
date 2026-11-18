from __future__ import annotations

from pathlib import Path

from groundtruth_analytics.procurement.input import LoadedInput, ProcurementInputAdapter
from groundtruth_analytics.procurement.pipeline import run_ingestion
from groundtruth_analytics.procurement.punjab import PunjabEprocProvider


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _fixture() -> Path:
    return _repository_root() / "fixtures/procurement/punjab-eproc-small.json"


def test_punjab_eproc_provider_normalizes_tenders_and_orgs() -> None:
    source = ProcurementInputAdapter(str(_fixture())).load()
    provider = PunjabEprocProvider()
    result = run_ingestion(provider, source)

    assert result.quality.input_records == 3
    assert result.quality.accepted_records == 3
    assert result.quality.rejected_records == 0

    records_by_id = {r.external_source_id: r for r in result.normalized_records}

    # First tender: Ludhiana PWD B&R
    ludhiana = records_by_id["2026_PWD_179387_1"]
    assert ludhiana.country_code == "IN"
    assert ludhiana.administrative_area == "Ludhiana"
    assert "Southern Bypass" in ludhiana.title
    assert ludhiana.sector == "works"
    assert len(ludhiana.bids) == 2
    assert ludhiana.bids[0].amount is not None
    assert ludhiana.bids[0].amount.currency == "INR"
    assert ludhiana.bids[0].amount.amount == 184000000
    assert len(ludhiana.awards) == 1
    assert ludhiana.awards[0].amount is not None
    assert ludhiana.awards[0].amount.currency == "INR"
    assert ludhiana.awards[0].amount.amount == 184000000
    assert len(ludhiana.contracts) == 1
    assert ludhiana.contracts[0].status == "active"

    # Second tender: Bathinda Water Resources (Canal lining)
    bathinda = records_by_id["2026_PWRD_114205_1"]
    assert bathinda.administrative_area == "Bathinda"
    assert "Bathinda Branch" in bathinda.title
    assert len(bathinda.bids) == 1
    assert bathinda.bids[0].amount is not None
    assert bathinda.bids[0].amount.currency == "INR"
    assert bathinda.bids[0].amount.amount == 291000000

    # Third tender: Amritsar Local Government (minimal/optional fields)
    amritsar = records_by_id["2026_DLG_109312_1"]
    assert amritsar.administrative_area == "Amritsar"
    assert "Stormwater Drainage" in amritsar.title


def test_punjab_eproc_provider_rejects_missing_tender_id() -> None:
    from datetime import UTC, datetime

    provider = PunjabEprocProvider()
    source = LoadedInput(
        documents=(
            {
                "tenders": [
                    {
                        "tenderTitle": "Missing ID tender",
                        "location": {"district": "Patiala"},
                    }
                ]
            },
        ),
        source_url="https://eproc.punjab.gov.in/nicgep/app",
        retrieved_at=datetime.now(UTC),
    )
    result = run_ingestion(provider, source)
    assert result.quality.rejected_records == 1
    assert any("required.tender_id" in issue.code for issue in result.outcomes[0].issues)
