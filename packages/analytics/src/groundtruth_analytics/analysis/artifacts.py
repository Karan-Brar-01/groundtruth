"""Versioned JSON analysis artifacts matching canonical database tables."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from groundtruth_analytics.analysis.models import ProcurementAnalysisResult
from groundtruth_analytics.identifiers import stable_analysis_id, stable_provider_id


def _ready(value: object) -> object:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, tuple):
        return [_ready(item) for item in value]
    if isinstance(value, list):
        return [_ready(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _ready(item) for key, item in value.items()}
    return value


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(_ready(payload), ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_analysis_artifacts(
    result: ProcurementAnalysisResult,
    output_dir: Path,
    computed_at: datetime,
    *,
    synthetic: bool,
) -> tuple[Path, ...]:
    """Write human-inspection summaries and database-ready, versioned row bundles."""

    resolution = result.resolution
    clusters = [
        {
            "id": cluster.cluster_id,
            "pipeline_run_id": None,
            "resolution_version": resolution.version,
            "canonical_organization_id": str(
                stable_provider_id("organization", cluster.canonical_external_id)
            ),
            "canonical_name": cluster.canonical_name,
            "confidence": cluster.confidence,
            "status": cluster.status,
            "member_count": len(cluster.member_external_ids),
            "evidence": {
                "aliases": cluster.aliases,
                "member_external_ids": cluster.member_external_ids,
            },
            "computed_at": computed_at,
        }
        for cluster in resolution.clusters
    ]
    members = [
        {
            "id": str(
                stable_analysis_id(
                    "organization-cluster-member",
                    resolution.version,
                    ":".join(
                        (
                            member.cluster_id,
                            member.organization_external_id,
                            member.normalized_alias,
                        )
                    ),
                )
            ),
            "cluster_id": member.cluster_id,
            "organization_id": str(
                stable_provider_id("organization", member.organization_external_id)
            ),
            "alias": member.alias,
            "normalized_alias": member.normalized_alias,
            "legal_name_key": member.legal_name_key,
            "confidence": member.confidence,
            "evidence": {"reasons": member.evidence},
        }
        for member in resolution.memberships
    ]
    candidates = []
    for candidate in resolution.candidates:
        organization_ids = sorted(
            (
                stable_provider_id("organization", candidate.organization_a_external_id),
                stable_provider_id("organization", candidate.organization_b_external_id),
            )
        )
        candidates.append(
            {
                "id": candidate.candidate_id,
                "pipeline_run_id": None,
                "organization_a_id": str(organization_ids[0]),
                "organization_b_id": str(organization_ids[1]),
                "resolution_version": resolution.version,
                "confidence": candidate.confidence,
                "decision": candidate.decision,
                "review_status": (
                    "pending" if candidate.decision == "manual_review" else "not_required"
                ),
                "evidence": {
                    "organization_a_external_id": candidate.organization_a_external_id,
                    "organization_b_external_id": candidate.organization_b_external_id,
                    "reasons": candidate.reasons,
                    "pair": asdict(candidate.evidence),
                },
                "reviewed_by": None,
                "reviewed_at": None,
            }
        )

    feature_rows = []
    for feature in result.features:
        row = asdict(feature)
        row["id"] = row.pop("feature_id")
        row.pop("external_source_id")
        row["pipeline_run_id"] = None
        row["computed_at"] = computed_at
        feature_rows.append(row)
    baseline_rows = []
    for score in result.baseline_scores:
        row = asdict(score)
        row["id"] = row.pop("score_id")
        row.pop("external_source_id")
        row["pipeline_run_id"] = None
        row["computed_at"] = computed_at
        baseline_rows.append(row)

    alias_summary = [
        asdict(cluster) for cluster in resolution.clusters if len(cluster.member_external_ids) > 1
    ]
    unresolved = [asdict(candidate) for candidate in resolution.manual_review_queue]
    outliers = [
        {
            "external_source_id": score.external_source_id,
            "baseline_outlier_score": score.baseline_outlier_score,
            "robust_score": score.robust_score,
            "isolation_forest_score": score.isolation_forest_score,
            "reasons": score.reasons,
        }
        for score in sorted(
            result.baseline_scores,
            key=lambda item: (-(item.baseline_outlier_score or -1), item.external_source_id),
        )[:10]
    ]

    payloads = {
        "alias_clusters.json": alias_summary,
        "unresolved_cases.json": unresolved,
        "feature_distributions.json": [asdict(item) for item in result.distributions],
        "highest_baseline_procurement_outliers.json": outliers,
        "db_organization_resolution_clusters.json": clusters,
        "db_organization_resolution_members.json": members,
        "db_organization_resolution_candidates.json": candidates,
        "db_procurement_features.json": feature_rows,
        "db_procurement_anomaly_baselines.json": baseline_rows,
    }
    paths: list[Path] = []
    for name, payload in payloads.items():
        path = output_dir / name
        _write(path, {"version": result.config.model_version, "rows": payload})
        paths.append(path)
    manifest = output_dir / "manifest.json"
    _write(
        manifest,
        {
            "feature_version": result.config.feature_version,
            "model_version": result.config.model_version,
            "resolution_version": resolution.version,
            "computed_at": computed_at,
            "rgs_calculated": False,
            "synthetic": synthetic,
            "candidate_pairs": resolution.candidate_pair_count,
            "possible_pairs": resolution.possible_pair_count,
            "manual_review_count": len(resolution.manual_review_queue),
            "files": sorted(payloads),
        },
    )
    paths.append(manifest)
    return tuple(paths)
