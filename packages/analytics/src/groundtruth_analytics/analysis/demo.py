"""Deterministic synthetic normalized records for offline mining tests and artifacts."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from groundtruth_analytics.normalization import normalize_string
from groundtruth_analytics.procurement.models import (
    Money,
    NormalizedAward,
    NormalizedBid,
    NormalizedContract,
    NormalizedOrganization,
    NormalizedProcurement,
    Provenance,
)

_SUPPLIERS = (
    ("supplier-abc-a", "ABC CONSTRUCCIONES S.A."),
    ("supplier-abc-b", "ABC CONSTRUCCIONES SA"),
    ("supplier-abc-c", "M/S ABC CONSTRUCCIONES S.A."),
    ("supplier-consulting", "ABC CONSULTORIA S.A."),
    ("supplier-east", "CONSTRUCTORA DEL ESTE S.A."),
    ("supplier-west", "CONSTRUCTORA DEL OESTE S.A."),
    ("supplier-rio", "OBRAS DEL RIO S.R.L."),
    ("supplier-sur", "CAMINOS DEL SUR S.A."),
    ("supplier-norte", "VIAL NORTE LTDA."),
    ("supplier-puente", "PUENTES PARAGUAYOS S.A."),
    ("supplier-rio", "OBRAS DEL RIO SRL"),
    ("supplier-abc-a", "ABC CONSTRUCCIONES S.A."),
)
_VALUES_MILLIONS = (100, 110, 105, 120, 125, 130, 140, 150, 160, 170, 180, 5000)
_TENDER_DAYS = (30, 32, 28, 35, 40, 38, 31, 29, 33, 36, 34, 2)
_COMPLETION_DELAYS = (0, 3, -2, 5, 8, 0, 4, 2, 6, 1, 10, 300)

_ALTERNATE_BIDDERS: dict[int, tuple[str, str]] = {
    1: ("recurring-bidder-alpha", "CONSORCIO ALFA VIAL S.A."),
    2: ("recurring-bidder-alpha", "CONSORCIO ALFA VIAL SA"),
    4: ("alternate-bidder-004", "OFERTA ALTERNATIVA 004 S.R.L."),
    5: ("alternate-bidder-005", "OFERTA ALTERNATIVA 005 S.R.L."),
    6: ("alternate-bidder-006", "OFERTA ALTERNATIVA 006 S.R.L."),
    7: ("recurring-bidder-rio", "SOCIEDAD RIO PARAGUAY S.A."),
    8: ("alternate-bidder-008", "OFERTA ALTERNATIVA 008 S.R.L."),
    9: ("alternate-bidder-009", "OFERTA ALTERNATIVA 009 S.R.L."),
    10: ("alternate-bidder-010", "OFERTA ALTERNATIVA 010 S.R.L."),
    11: ("recurring-bidder-rio", "SOCIEDAD RIO PARAGUAY SA"),
}


def _organization(
    external_id: str,
    name: str,
    roles: tuple[str, ...],
    organization_type: str,
    address: str,
) -> NormalizedOrganization:
    return NormalizedOrganization(
        external_source_id=external_id,
        canonical_name=name,
        normalized_name=normalize_string(name),
        roles=roles,
        organization_type=organization_type,
        registration_id=None,
        country_code="PY",
        address_text=address,
    )


def demo_analysis_records() -> tuple[NormalizedProcurement, ...]:
    """Return twelve source-agnostic processes with aliases and one strong value outlier."""

    base = datetime(2024, 1, 1, tzinfo=UTC)
    records: list[NormalizedProcurement] = []
    for index, (
        (supplier_id, supplier_name),
        value_millions,
        tender_days,
        completion_delay,
    ) in enumerate(
        zip(_SUPPLIERS, _VALUES_MILLIONS, _TENDER_DAYS, _COMPLETION_DELAYS, strict=True),
        start=1,
    ):
        external_id = f"analysis-demo-{index:03d}"
        buyer_id = "buyer-roads" if index <= 8 else "buyer-works"
        buyer_name = "Dirección Nacional de Vialidad" if index <= 8 else "Ministerio de Obras"
        buyer_address = "Asunción, Capital" if index <= 8 else "San Lorenzo, Central"
        supplier_address = (
            "Asunción, Capital"
            if supplier_id.startswith("supplier-abc")
            else (f"Distrito {index}, Paraguay")
        )
        tender_start = base + timedelta(days=(index - 1) * 40)
        tender_end = tender_start + timedelta(days=tender_days)
        award_at = tender_end + timedelta(days=5 if index < 12 else 90)
        execution_start = award_at + timedelta(days=10)
        planned_completion = execution_start + timedelta(days=180)
        actual_completion = planned_completion + timedelta(days=completion_delay)
        amount = Money(Decimal(value_millions * 1_000_000), "PYG")

        organizations = [
            _organization(
                buyer_id,
                buyer_name,
                ("buyer", "procuringEntity"),
                "government",
                buyer_address,
            ),
            _organization(
                supplier_id,
                supplier_name,
                ("supplier", "tenderer"),
                "company",
                supplier_address,
            ),
        ]
        alternate = _ALTERNATE_BIDDERS.get(index)
        if alternate is not None:
            alternate_id, alternate_name = alternate
            organizations.append(
                _organization(
                    alternate_id,
                    alternate_name,
                    ("tenderer",),
                    "company",
                    f"Ciudad Alterna {index}, Paraguay",
                )
            )

        payload_hash = hashlib.sha256(external_id.encode()).hexdigest()
        records.append(
            NormalizedProcurement(
                external_source_id=external_id,
                title=f"Synthetic road works package {index:03d}",
                description="Deterministic synthetic analytics fixture; not factual evidence.",
                status="complete",
                procurement_method="open",
                sector="works",
                country_code="PY",
                administrative_area="Central",
                locality=f"Fixture locality {index:03d}",
                tender_start_at=tender_start,
                tender_end_at=tender_end,
                buyer_id=buyer_id,
                organizations=tuple(organizations),
                bids=tuple(
                    NormalizedBid(
                        external_source_id=f"bid-{index:03d}-{bid_index}",
                        status="valid",
                        amount=amount,
                        submitted_at=tender_end - timedelta(days=bid_index),
                        bidder_ids=(bidder_id,),
                    )
                    for bid_index, bidder_id in enumerate(
                        (supplier_id, *(() if alternate is None else (alternate[0],))), start=1
                    )
                ),
                awards=(
                    NormalizedAward(
                        external_source_id=f"award-{index:03d}",
                        status="active",
                        title=f"Synthetic award {index:03d}",
                        amount=amount,
                        awarded_at=award_at,
                        supplier_ids=(supplier_id,),
                    ),
                ),
                contracts=(
                    NormalizedContract(
                        external_source_id=f"contract-{index:03d}",
                        award_ids=(f"award-{index:03d}",),
                        title=f"Synthetic contract {index:03d}",
                        description=None,
                        status="complete",
                        amount=amount,
                        signed_at=award_at + timedelta(days=2),
                        execution_start_at=execution_start,
                        planned_completion_at=planned_completion,
                        actual_completion_at=actual_completion,
                        amendment_count=0 if index < 12 else 6,
                    ),
                ),
                provenance=Provenance(
                    provider_key="analysis-demo",
                    source_url="fixture://analytics/procurement-analysis-v1",
                    external_source_id=external_id,
                    retrieved_at=datetime(2025, 1, 1, tzinfo=UTC),
                    payload_hash=payload_hash,
                    license_name="Synthetic fixture; not for factual use",
                    package_version="1.0.0",
                    release_date=award_at,
                    raw_record_type="synthetic-normalized-fixture",
                ),
                issues=(),
            )
        )
    return tuple(records)
