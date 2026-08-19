from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from groundtruth_analytics.spatial.artifacts import write_spatial_artifacts
from groundtruth_analytics.spatial.mining import analyze_spatial_relations
from groundtruth_analytics.spatial.provider import DemoLocationProvider
from groundtruth_analytics.spatial.resolution import resolve_locations


def test_location_resolution_preserves_geometry_provenance_and_confidence() -> None:
    result = resolve_locations(DemoLocationProvider().observations())

    assert len(result.locations) == 7
    assert result.unresolved == ()
    assert [
        sum(location.confidence == level for location in result.locations)
        for level in ("HIGH", "MEDIUM", "LOW")
    ] == [3, 3, 1]
    assert all(location.geometry_wkt for location in result.locations)
    assert all(location.geometry_source for location in result.locations)
    assert all(location.location_method for location in result.locations)
    assert all(location.original_location_text for location in result.locations)
    assert all(
        location.review_status in {"validated", "unverified"}
        for location in result.locations
    )
    assert all(
        location.provenance["text_geocoding_performed"] is False
        for location in result.locations
    )


def test_vague_text_without_geometry_is_not_geocoded() -> None:
    source = DemoLocationProvider().observations()[0]
    unresolved_source = replace(
        source,
        geometry_geojson=None,
        location_method="administrative_text_only",
        original_location_text="Central",
    )

    result = resolve_locations((unresolved_source,))

    assert result.locations == ()
    assert len(result.unresolved) == 1
    assert result.unresolved[0].original_location_text == "Central"
    assert result.unresolved[0].reason == "MISSING_SOURCE_GEOMETRY_NO_TEXT_GEOCODING"


def test_low_confidence_geometry_is_retained_but_not_automatically_mined() -> None:
    resolution = resolve_locations(DemoLocationProvider().observations())
    low = next(location for location in resolution.locations if location.confidence == "LOW")
    analysis = analyze_spatial_relations(resolution)

    assert low.project_external_source_id == "demo-py-007"
    assert low.automatic_analysis_eligible is False
    assert analysis.eligible_geometry_count == 6
    assert all(
        low.project_id not in {relation.project_a_id, relation.project_b_id}
        for relation in analysis.relations
    )


def test_spatial_relations_detect_fixture_patterns_with_rtree_candidates() -> None:
    analysis = analyze_spatial_relations(
        resolve_locations(DemoLocationProvider().observations())
    )
    by_projects = {
        frozenset(
            (
                relation.project_a_external_source_id,
                relation.project_b_external_source_id,
            )
        ): relation
        for relation in analysis.relations
    }

    footprint = by_projects[frozenset(("demo-py-003", "demo-py-006"))]
    corridor = by_projects[frozenset(("demo-py-002", "demo-py-004"))]
    nearby = by_projects[frozenset(("demo-py-001", "demo-py-005"))]
    assert footprint.relation_types == ("high_overlap", "near_duplicate_footprint")
    assert footprint.overlap_ratio > 0.95
    assert footprint.hausdorff_distance_m < 100
    assert "repeated_corridor" in corridor.relation_types
    assert corridor.shared_corridor_length_m is not None
    assert nearby.relation_types == ("nearby_project",)
    assert 700 < nearby.minimum_distance_m < 800

    possible_pairs = analysis.eligible_geometry_count * (analysis.eligible_geometry_count - 1) // 2
    assert analysis.candidate_pair_count == 3
    assert analysis.candidate_pair_count < possible_pairs
    assert all(relation.semantic_similarity is None for relation in analysis.relations)


def test_spatial_artifacts_are_database_ready_and_versioned(tmp_path: Path) -> None:
    result = analyze_spatial_relations(
        resolve_locations(DemoLocationProvider().observations())
    )
    paths = write_spatial_artifacts(
        result,
        tmp_path,
        datetime(2025, 1, 1, tzinfo=UTC),
        synthetic=True,
    )

    assert len(paths) == 5
    summary = json.loads((tmp_path / "spatial_summary.json").read_text(encoding="utf-8"))
    assert summary["confidence_distribution"] == {"HIGH": 3, "MEDIUM": 3, "LOW": 1}
    assert summary["relation_type_counts"] == {
        "high_overlap": 1,
        "near_duplicate_footprint": 1,
        "nearby_project": 2,
        "repeated_corridor": 1,
    }
    assert summary["text_geocoding_performed"] is False
    assert summary["rgs_calculated"] is False

    geometry_bundle = json.loads(
        (tmp_path / "db_project_geometries.json").read_text(encoding="utf-8")
    )
    assert all(row["geometry"].startswith("SRID=4326;") for row in geometry_bundle["rows"])
    assert all("textual_location" in row for row in geometry_bundle["rows"])

    relation_bundle = json.loads(
        (tmp_path / "db_spatial_overlap_edges.json").read_text(encoding="utf-8")
    )
    assert all(row["relation_types"] for row in relation_bundle["rows"])
    assert all(row["review_status"] == "unreviewed" for row in relation_bundle["rows"])
