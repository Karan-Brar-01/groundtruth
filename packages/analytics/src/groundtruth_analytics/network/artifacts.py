"""Database-ready and review-friendly network analysis artifacts."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from groundtruth_analytics.network.models import NetworkAnalysisResult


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


def write_network_artifacts(
    result: NetworkAnalysisResult,
    output_dir: Path,
    computed_at: datetime,
    *,
    synthetic: bool,
) -> tuple[Path, ...]:
    """Write versioned evidence without implying wrongdoing or a fused risk score."""

    common = {"pipeline_run_id": None, "computed_at": computed_at}
    organization_project_rows = [
        {
            "id": edge.edge_id,
            "organization_id": edge.organization_id,
            "project_id": edge.project_id,
            "pipeline_run_id": None,
            "feature_version": edge.feature_version,
            "relationship": edge.relationship,
            "occurrence_count": edge.occurrence_count,
            "evidence": {
                **edge.evidence,
                "organization_cluster_id": edge.organization_cluster_id,
                "project_external_source_id": edge.project_external_source_id,
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for edge in result.organization_project_edges
    ]
    cobid_rows = [
        {
            "id": edge.edge_id,
            "organization_a_id": edge.organization_a_id,
            "organization_b_id": edge.organization_b_id,
            "cluster_a_id": edge.cluster_a_id,
            "cluster_b_id": edge.cluster_b_id,
            "pipeline_run_id": None,
            "feature_version": edge.feature_version,
            "tender_count": edge.tender_count,
            "repeated_count": edge.repeated_count,
            "project_ids": edge.project_ids,
            "evidence": {
                **edge.evidence,
                "project_external_source_ids": edge.project_external_source_ids,
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for edge in result.cobid_edges
    ]
    graph_feature_rows = [
        {
            "id": feature.feature_id,
            "project_id": feature.project_id,
            "organization_id": feature.organization_id,
            "pipeline_run_id": None,
            "feature_version": feature.feature_version,
            "degree": feature.degree,
            "weighted_degree": feature.weighted_degree,
            "pagerank": feature.pagerank,
            "betweenness": None,
            "community_id": feature.community_id,
            "repeated_cobid_count": feature.repeated_cobid_count,
            "agency_concentration": feature.agency_concentration,
            "supplier_concentration": feature.supplier_concentration,
            "provenance": {
                **feature.provenance,
                "external_source_id": feature.external_source_id,
                "label": feature.label,
                "organization_cluster_id": feature.organization_cluster_id,
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for feature in result.graph_features
    ]
    group_rows = [
        {
            "id": group.group_id,
            "pipeline_run_id": None,
            "feature_version": group.feature_version,
            "member_count": group.member_count,
            "tender_count": group.tender_count,
            "repeated_edge_count": group.repeated_edge_count,
            "project_ids": group.project_ids,
            "evidence": {
                **group.evidence,
                "project_external_source_ids": group.project_external_source_ids,
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for group in result.recurring_groups
    ]
    member_rows = [
        {
            "id": member.member_id,
            "group_id": member.group_id,
            "organization_id": member.organization_id,
            "organization_cluster_id": member.organization_cluster_id,
            "weighted_degree_within_group": member.weighted_degree_within_group,
            "evidence": {**member.evidence, "label": member.label, "synthetic": synthetic},
        }
        for member in result.recurring_group_members
    ]
    summary = {
        "feature_version": result.config.feature_version,
        "resolution_version": result.resolution_version,
        "synthetic": synthetic,
        "organization_project_edge_count": len(result.organization_project_edges),
        "cobid_edge_count": len(result.cobid_edges),
        "repeated_cobid_edge_count": sum(
            edge.repeated_count > 0 for edge in result.cobid_edges
        ),
        "recurring_group_count": len(result.recurring_groups),
        "tender_local_pair_count": result.tender_local_pair_count,
        "betweenness_computed": False,
        "rgs_calculated": False,
        "interpretation": (
            "Descriptive relationship evidence for human review; repeated appearances alone "
            "do not establish improper conduct."
        ),
        "computed_at": computed_at,
    }

    bundles = (
        (
            "db_organization_project_edges.json",
            "groundtruth.organization_project_edges",
            organization_project_rows,
        ),
        ("db_organization_cobid_edges.json", "groundtruth.organization_cobid_edges", cobid_rows),
        ("db_graph_features.json", "groundtruth.graph_features", graph_feature_rows),
        ("db_recurring_bidder_groups.json", "groundtruth.recurring_bidder_groups", group_rows),
        (
            "db_recurring_bidder_group_members.json",
            "groundtruth.recurring_bidder_group_members",
            member_rows,
        ),
    )
    paths: list[Path] = []
    for filename, table, rows in bundles:
        path = output_dir / filename
        _write(
            path,
            {
                "table": table,
                "feature_version": result.config.feature_version,
                **common,
                "rows": rows,
            },
        )
        paths.append(path)
    summary_path = output_dir / "network_summary.json"
    _write(summary_path, summary)
    paths.append(summary_path)
    return tuple(paths)
