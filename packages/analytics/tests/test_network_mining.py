from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from groundtruth_analytics.analysis.demo import demo_analysis_records
from groundtruth_analytics.network.artifacts import write_network_artifacts
from groundtruth_analytics.network.mining import analyze_network
from groundtruth_analytics.network.models import GraphFeature, NetworkAnalysisResult
from groundtruth_analytics.resolution.pipeline import resolve_organizations


def _feature(result: NetworkAnalysisResult, cluster_id: str) -> GraphFeature:
    return next(
        item
        for item in result.graph_features
        if item.organization_cluster_id == cluster_id
    )


def test_network_features_are_deterministic_and_evidence_preserving() -> None:
    records = demo_analysis_records()
    first = analyze_network(records)
    second = analyze_network(records)

    assert first == second
    assert first.config.feature_version == "network-features-v1"
    assert first.tender_local_pair_count == 10
    assert len(first.cobid_edges) == 8
    assert all(edge.project_external_source_ids for edge in first.cobid_edges)
    assert all(edge.tender_count == len(edge.project_ids) for edge in first.cobid_edges)
    assert all(feature.betweenness is None for feature in first.graph_features)


def test_repeated_cobids_and_recurring_groups_use_resolved_identities() -> None:
    result = analyze_network(demo_analysis_records())
    resolution = resolve_organizations(demo_analysis_records())
    repeated = [edge for edge in result.cobid_edges if edge.repeated_count > 0]

    assert len(repeated) == 2
    assert {edge.tender_count for edge in repeated} == {2}
    assert {
        edge.project_external_source_ids for edge in repeated
    } == {
        ("analysis-demo-001", "analysis-demo-002"),
        ("analysis-demo-007", "analysis-demo-011"),
    }
    assert len(result.recurring_groups) == 2
    assert all(group.member_count == 2 for group in result.recurring_groups)
    assert all(group.tender_count == 2 for group in result.recurring_groups)

    abc = _feature(result, resolution.entity_to_cluster["supplier-abc-a"])
    rio = _feature(result, resolution.entity_to_cluster["supplier-rio"])
    assert abc.repeated_cobid_count == 1
    assert rio.repeated_cobid_count == 1
    assert abc.agency_concentration == 0.75
    assert rio.agency_concentration == 0.5


def test_sparse_construction_only_generates_pairs_within_tenders() -> None:
    result = analyze_network(demo_analysis_records())
    organization_count = sum(
        feature.node_type == "organization" for feature in result.graph_features
    )
    possible_global_pairs = organization_count * (organization_count - 1) // 2

    assert result.tender_local_pair_count < possible_global_pairs
    assert result.tender_local_pair_count == sum(
        len({bidder for bid in record.bids for bidder in bid.bidder_ids})
        * (len({bidder for bid in record.bids for bidder in bid.bidder_ids}) - 1)
        // 2
        for record in demo_analysis_records()
    )


def test_missing_bid_data_yields_no_invented_cobid_evidence() -> None:
    first = demo_analysis_records()[0]
    without_bids = replace(first, bids=())
    result = analyze_network((without_bids,))

    project = next(
        feature
        for feature in result.graph_features
        if feature.external_source_id == first.external_source_id
    )
    assert result.cobid_edges == ()
    assert result.recurring_groups == ()
    assert project.repeated_cobid_count == 0
    assert all(edge.relationship != "BID_ON" for edge in result.organization_project_edges)


def test_network_artifacts_are_database_ready_and_cautiously_worded(
    tmp_path: Path,
) -> None:
    result = analyze_network(demo_analysis_records())
    paths = write_network_artifacts(
        result,
        tmp_path,
        datetime(2025, 1, 1, tzinfo=UTC),
        synthetic=True,
    )

    assert len(paths) == 6
    summary = json.loads((tmp_path / "network_summary.json").read_text(encoding="utf-8"))
    assert summary["recurring_group_count"] == 2
    assert summary["betweenness_computed"] is False
    assert summary["rgs_calculated"] is False

    features = json.loads((tmp_path / "db_graph_features.json").read_text(encoding="utf-8"))
    assert features["table"] == "groundtruth.graph_features"
    assert all(row["feature_version"] == "network-features-v1" for row in features["rows"])
    assert all(row["betweenness"] is None for row in features["rows"])

    rendered = " ".join(path.read_text(encoding="utf-8") for path in paths).lower()
    assert "collusion" not in rendered
    assert "fraud" not in rendered
