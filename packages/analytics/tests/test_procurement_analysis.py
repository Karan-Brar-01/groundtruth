from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from groundtruth_analytics.analysis.artifacts import write_analysis_artifacts
from groundtruth_analytics.analysis.demo import demo_analysis_records
from groundtruth_analytics.analysis.procurement import analyze_procurement
from groundtruth_analytics.procurement.input import ProcurementInputAdapter
from groundtruth_analytics.procurement.models import normalized_to_dict
from groundtruth_analytics.procurement.paraguay import ParaguayOCDSProvider
from groundtruth_analytics.procurement.pipeline import run_ingestion
from groundtruth_analytics.procurement.serialization import load_normalized_bundle

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def test_supported_procurement_features_are_reproducible() -> None:
    records = demo_analysis_records()
    first = analyze_procurement(records)
    second = analyze_procurement(records)

    assert first == second
    assert len(first.features) == 12
    outlier_feature = next(
        feature for feature in first.features if feature.external_source_id == "analysis-demo-012"
    )
    assert str(outlier_feature.contract_value) == "5000000000"
    assert outlier_feature.currency == "PYG"
    assert outlier_feature.tender_duration_days == 2
    assert outlier_feature.bidder_count == 1
    assert outlier_feature.single_bid is True
    assert outlier_feature.award_delay_days == 90
    assert outlier_feature.completion_delay_days == 300
    assert outlier_feature.amendment_count == 6
    assert outlier_feature.comparable_value_robust_z is not None
    assert outlier_feature.comparable_value_robust_z > 10


def test_isolation_forest_and_robust_baselines_rank_known_outlier_first() -> None:
    result = analyze_procurement(demo_analysis_records())
    ranked = sorted(
        result.baseline_scores,
        key=lambda score: (-(score.baseline_outlier_score or -1), score.external_source_id),
    )

    assert ranked[0].external_source_id == "analysis-demo-012"
    assert ranked[0].isolation_forest_score == 1.0
    assert ranked[0].robust_score == 1.0
    assert ranked[0].baseline_outlier_score == 1.0
    assert "ISOLATION_FOREST_HIGH" in ranked[0].reasons
    assert all(score.model_version == "procurement-baseline-v1" for score in ranked)


def test_analysis_artifacts_are_versioned_and_database_ready(tmp_path: Path) -> None:
    result = analyze_procurement(demo_analysis_records())
    paths = write_analysis_artifacts(
        result,
        tmp_path,
        datetime(2025, 1, 1, tzinfo=UTC),
        synthetic=True,
    )

    assert len(paths) == 10
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["resolution_version"] == "entity-resolution-v1"
    assert manifest["feature_version"] == "procurement-features-v1"
    assert manifest["model_version"] == "procurement-baseline-v1"
    assert manifest["rgs_calculated"] is False
    assert manifest["manual_review_count"] >= 1

    feature_bundle = json.loads(
        (tmp_path / "db_procurement_features.json").read_text(encoding="utf-8")
    )
    assert len(feature_bundle["rows"]) == 12
    assert all("project_id" in row and "feature_version" in row for row in feature_bundle["rows"])
    assert all("external_source_id" not in row for row in feature_bundle["rows"])

    baseline_bundle = json.loads(
        (tmp_path / "db_procurement_anomaly_baselines.json").read_text(encoding="utf-8")
    )
    assert all(row["model_version"] == "procurement-baseline-v1" for row in baseline_bundle["rows"])
    assert not (tmp_path / "db_reality_gap_scores.json").exists()


def test_normalized_bundle_round_trips_into_provider_neutral_analysis(tmp_path: Path) -> None:
    records = demo_analysis_records()
    path = tmp_path / "normalized.json"
    path.write_text(
        json.dumps(
            {
                "provider": "analysis-demo",
                "schema_version": "1.0.0",
                "records": [normalized_to_dict(record) for record in records],
            },
            default=str,
        ),
        encoding="utf-8",
    )

    loaded = load_normalized_bundle(path)

    assert loaded == records
    assert analyze_procurement(loaded).config.model_version == "procurement-baseline-v1"


def test_missing_optional_procurement_data_stays_null() -> None:
    fixture = REPOSITORY_ROOT / "fixtures/procurement/paraguay-ocds-small.json"
    ingestion = run_ingestion(ParaguayOCDSProvider(), ProcurementInputAdapter(str(fixture)).load())
    result = analyze_procurement(ingestion.normalized_records)
    incomplete = next(
        feature for feature in result.features if feature.external_source_id.endswith("fixture-002")
    )

    assert incomplete.contract_value is None
    assert incomplete.bidder_count is None
    assert incomplete.single_bid is None
    assert incomplete.completion_delay_days is None
    assert all(score.isolation_forest_score is None for score in result.baseline_scores)
