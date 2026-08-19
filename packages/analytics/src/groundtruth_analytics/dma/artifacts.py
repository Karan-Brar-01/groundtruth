"""Database-ready DMA intelligence and RGS artifacts."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from groundtruth_analytics.dma.models import ScoringResult, TemporalMiningResult


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_dma_artifacts(
    temporal: TemporalMiningResult,
    scoring: ScoringResult,
    output_dir: Path,
    computed_at: datetime,
    *,
    synthetic: bool,
) -> tuple[Path, ...]:
    temporal_rows = [
        {
            "id": item.feature_id,
            "project_id": item.project_id,
            "pipeline_run_id": None,
            "feature_version": item.feature_version,
            "normalization_version": item.normalization_version,
            "first_meaningful_change_at": item.first_meaningful_change_at,
            "major_change_point_at": item.major_change_point_at,
            "peak_activity_at": item.peak_activity_at,
            "stabilization_at": item.stabilization_at,
            "activity_start_offset_days": item.activity_start_offset_days,
            "activity_magnitude": item.activity_magnitude,
            "activity_duration_days": item.activity_duration_days,
            "change_point_count": item.change_point_count,
            "change_during_execution": item.change_during_execution,
            "pre_start_change": item.pre_start_change,
            "cluster_id": item.cluster_id,
            "cluster_description": None,
            "cluster_distance": item.cluster_distance,
            "signature": item.signature_vector,
            "provenance": {
                **item.provenance,
                "project_external_source_id": item.project_external_source_id,
                "post_completion_change": item.post_completion_change,
                "change_points": [
                    {
                        "event_date": point.event_date,
                        "magnitude": point.magnitude,
                        "threshold": point.threshold,
                        "meaningful": point.meaningful,
                        "feature_deltas": point.feature_deltas,
                        "quality_score": point.quality_score,
                    }
                    for point in item.change_points
                ],
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for item in temporal.signatures
    ]
    interpretation_rows = [
        {
            "id": item.interpretation_id,
            "cluster_id": item.cluster_id,
            "clustering_version": item.clustering_version,
            "interpretation_version": item.interpretation_version,
            "member_count": len(item.member_project_ids),
            "summary": item.summary,
            "evidence": {
                **item.comparative_evidence,
                "member_project_ids": item.member_project_ids,
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for item in temporal.interpretations
    ]
    component_rows = [
        {
            "id": item.score_id,
            "project_id": item.project_id,
            "pipeline_run_id": None,
            "component": item.component,
            "raw_score": item.raw_score,
            "normalized_score": item.normalized_score,
            "weight": item.effective_weight,
            "contribution": item.contribution,
            "model_version": item.model_version,
            "evidence": {
                **item.evidence,
                "project_external_source_id": item.project_external_source_id,
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for score in scoring.scores
        for item in score.component_scores
    ]
    rgs_rows = [
        {
            "id": item.rgs_id,
            "project_id": item.project_id,
            "pipeline_run_id": None,
            "score": item.score,
            "scoring_version": item.scoring_version,
            "is_current": True,
            "methodology": item.methodology,
            "provenance": {
                **item.provenance,
                "project_external_source_id": item.project_external_source_id,
                "available_components": item.available_components,
                "synthetic": synthetic,
            },
            "calculated_at": computed_at,
        }
        for item in scoring.scores
        if item.score is not None
    ]
    explanation_rows = [
        {
            "id": item.explanation_id,
            "reality_gap_score_id": item.rgs_id,
            "component": item.component,
            "code": item.code,
            "severity": item.severity,
            "message": item.message,
            "evidence": item.evidence,
            "sort_order": item.sort_order,
        }
        for score in scoring.scores
        for item in score.explanations
    ]
    bundles = (
        ("db_temporal_features.json", "groundtruth.temporal_features", temporal_rows),
        (
            "db_physical_signature_cluster_interpretations.json",
            "groundtruth.physical_signature_cluster_interpretations",
            interpretation_rows,
        ),
        (
            "db_anomaly_component_scores.json",
            "groundtruth.anomaly_component_scores",
            component_rows,
        ),
        ("db_reality_gap_scores.json", "groundtruth.reality_gap_scores", rgs_rows),
        (
            "db_anomaly_explanations.json",
            "groundtruth.anomaly_explanations",
            explanation_rows,
        ),
    )
    paths: list[Path] = []
    for filename, table, rows in bundles:
        path = output_dir / filename
        _write(
            path,
            {
                "table": table,
                "scoring_version": scoring.config.scoring_version,
                "computed_at": computed_at,
                "rows": rows,
            },
        )
        paths.append(path)
    summary_path = output_dir / "dma_summary.json"
    _write(
        summary_path,
        {
            "temporal_feature_version": temporal.config.feature_version,
            "normalization_version": temporal.config.normalization_version,
            "clustering_version": temporal.config.clustering_version,
            "interpretation_version": temporal.config.interpretation_version,
            "scoring_version": scoring.config.scoring_version,
            "synthetic": synthetic,
            "project_count": len(scoring.scores),
            "cluster_count": len(temporal.interpretations),
            "scored_project_count": sum(item.score is not None for item in scoring.scores),
            "not_fraud_probability": True,
            "computed_at": computed_at,
        },
    )
    paths.append(summary_path)
    return tuple(paths)
