from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from pglast import parse_sql

from groundtruth_analytics.analysis.demo import demo_analysis_records
from groundtruth_analytics.dma.artifacts import write_dma_artifacts
from groundtruth_analytics.dma.demo import demo_physical_series
from groundtruth_analytics.dma.evaluation import (
    evaluate_demo_intelligence,
    run_demo_intelligence,
    write_evaluation_artifacts,
)
from groundtruth_analytics.dma.models import ComponentInput, ScoringConfig
from groundtruth_analytics.dma.scoring import calculate_rgs
from groundtruth_analytics.dma.temporal import analyze_physical_development

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DMA_MIGRATION = REPOSITORY_ROOT / "supabase/migrations/0006_dma_intelligence.sql"


def test_temporal_mining_detects_change_and_preserves_separate_timelines() -> None:
    result = analyze_physical_development(demo_physical_series(demo_analysis_records()))
    signatures = {item.project_external_source_id: item for item in result.signatures}

    assert len(signatures) == 12
    assert signatures["analysis-demo-003"].activity_start_offset_days is not None
    assert signatures["analysis-demo-003"].activity_start_offset_days < 0
    assert signatures["analysis-demo-004"].activity_start_offset_days is not None
    assert signatures["analysis-demo-004"].activity_start_offset_days > 90
    assert signatures["analysis-demo-006"].first_meaningful_change_at is None
    assert signatures["analysis-demo-006"].change_point_count == 0
    assert all(item.activity_magnitude >= 0 for item in signatures.values())
    assert all(item.activity_duration_days >= 0 for item in signatures.values())
    assert all(
        item.provenance["administrative_and_physical_streams_kept_separate"] is True
        for item in signatures.values()
    )
    assert all(
        abs(value) <= 8
        for item in signatures.values()
        for observation in item.normalized_observations
        for value in observation.normalized_features.values()
    )


def test_signature_clusters_are_discovered_before_interpretation_and_deterministic() -> None:
    series = demo_physical_series(demo_analysis_records())
    first = analyze_physical_development(series)
    second = analyze_physical_development(series)

    assert first == second
    assert len(first.interpretations) == 3
    assert len({item.cluster_id for item in first.signatures}) == 3
    assert all(item.cluster_id is not None for item in first.signatures)
    assert all(item.cluster_distance is not None for item in first.signatures)
    assert all(
        interpretation.comparative_evidence["generated_after_clustering"] is True
        and interpretation.comparative_evidence["preassigned_archetype"] is False
        for interpretation in first.interpretations
    )
    assert all(interpretation.summary for interpretation in first.interpretations)


def test_rgs_is_weighted_transparent_and_handles_missing_views_explicitly() -> None:
    values = {
        "procurement": 0.8,
        "network": 0.6,
        "temporal": 0.4,
        "physical": 0.2,
        "spatial": None,
    }
    inputs = tuple(
        ComponentInput(
            project_id="00000000-0000-4000-8000-000000000001",
            project_external_source_id="test-project",
            component=component,  # type: ignore[arg-type]
            raw_score=value,
            normalized_score=value,
            evidence={},
        )
        for component, value in values.items()
    )
    first = calculate_rgs(inputs)
    second = calculate_rgs(inputs)
    score = first.scores[0]

    assert first == second
    assert score.score is not None
    assert round(score.score, 6) == round((80 * 0.25 + 60 * 0.15 + 40 * 0.25 + 20 * 0.25) / 0.9, 6)
    assert len(score.component_scores) == 5
    spatial = next(item for item in score.component_scores if item.component == "spatial")
    assert spatial.normalized_score == 0
    assert spatial.effective_weight == 0
    assert spatial.evidence["missing"] is True
    assert score.methodology["not_fraud_probability"] is True


def test_rgs_requires_configured_minimum_evidence_views() -> None:
    inputs = (
        ComponentInput("project", "external", "procurement", 0.8, 0.8, {}),
        ComponentInput("project", "external", "network", 0.7, 0.7, {}),
    )
    result = calculate_rgs(inputs, ScoringConfig(minimum_available_components=3))

    assert result.scores[0].score is None
    assert result.scores[0].available_components == 2


def test_demo_evaluation_covers_distribution_ablation_and_injection_recovery() -> None:
    run, report = evaluate_demo_intelligence(top_k=5)
    injection = report["synthetic_anomaly_injection_recovery"]
    ablation = report["ablation"]
    top_rows = report["top_k"]

    assert len(run.scoring.scores) == 12
    assert report["project_count"] == 12
    assert isinstance(ablation, dict)
    assert set(ablation) == {
        "procurement",
        "network",
        "temporal",
        "physical",
        "spatial",
    }
    assert isinstance(top_rows, list)
    assert len(top_rows) == 5
    assert isinstance(injection, dict)
    assert injection["recovered_in_top_k"] is True
    assert injection["injected_rank"] < injection["baseline_rank"]
    assert report["not_fraud_probability"] is True


def test_dma_artifacts_are_database_ready_and_interpretations_are_separate(
    tmp_path: Path,
) -> None:
    run = run_demo_intelligence()
    computed_at = datetime(2025, 1, 1, tzinfo=UTC)
    paths = write_dma_artifacts(
        run.temporal,
        run.scoring,
        tmp_path,
        computed_at,
        synthetic=True,
    )
    _, report = evaluate_demo_intelligence()
    evaluation_paths = write_evaluation_artifacts(report, tmp_path, computed_at)

    assert len(paths) == 6
    assert len(evaluation_paths) == 2
    temporal = json.loads((tmp_path / "db_temporal_features.json").read_text())
    interpretations = json.loads(
        (tmp_path / "db_physical_signature_cluster_interpretations.json").read_text()
    )
    components = json.loads(
        (tmp_path / "db_anomaly_component_scores.json").read_text()
    )
    scores = json.loads((tmp_path / "db_reality_gap_scores.json").read_text())
    explanations = json.loads((tmp_path / "db_anomaly_explanations.json").read_text())

    assert len(temporal["rows"]) == 12
    assert all(row["cluster_description"] is None for row in temporal["rows"])
    assert all(
        row["evidence"]["generated_after_clustering"] is True
        for row in interpretations["rows"]
    )
    assert len(components["rows"]) == 60
    assert {row["component"] for row in components["rows"]} == {
        "procurement",
        "network",
        "temporal",
        "physical",
        "spatial",
    }
    assert len(scores["rows"]) == 12
    assert all(row["methodology"]["not_fraud_probability"] is True for row in scores["rows"])
    assert all(row["code"].isupper() for row in explanations["rows"])
    assert (tmp_path / "top_k_review.csv").is_file()


def test_dma_migration_adds_normalized_temporal_fields_and_internal_interpretations() -> None:
    sql = DMA_MIGRATION.read_text(encoding="utf-8")
    normalized = " ".join(sql.lower().split())

    assert parse_sql(sql)
    assert "add column activity_magnitude numeric" in normalized
    assert "add column activity_duration_days integer" in normalized
    assert "add column change_point_count integer" in normalized
    assert "add column signature jsonb" in normalized
    assert "create table groundtruth.physical_signature_cluster_interpretations" in normalized
    assert (
        "alter table groundtruth.physical_signature_cluster_interpretations enable row level "
        "security"
        in normalized
    )
    assert "to anon" not in normalized
