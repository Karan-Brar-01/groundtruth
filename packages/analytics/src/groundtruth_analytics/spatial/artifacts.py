"""Versioned location-resolution and spatial-relation artifacts."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from groundtruth_analytics.spatial.models import SpatialAnalysisResult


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


def write_spatial_artifacts(
    result: SpatialAnalysisResult,
    output_dir: Path,
    computed_at: datetime,
    *,
    synthetic: bool,
) -> tuple[Path, ...]:
    """Write canonical table rows plus human-readable resolution summaries."""

    geometry_rows = [
        {
            "id": location.geometry_id,
            "project_id": location.project_id,
            "data_source_id": None,
            "pipeline_run_id": None,
            "external_source_id": location.external_location_id,
            "geometry": f"SRID=4326;{location.geometry_wkt}",
            "geometry_source": location.geometry_source,
            "geometry_method": location.location_method,
            "confidence": location.confidence,
            "textual_location": location.original_location_text,
            "validation_status": location.review_status,
            "is_primary": True,
            "provenance": {
                **location.provenance,
                "automatic_analysis_eligible": location.automatic_analysis_eligible,
                "synthetic": synthetic,
            },
        }
        for location in result.resolution.locations
    ]
    point_rows = [
        {
            "id": location.location_id,
            "project_id": location.project_id,
            "data_source_id": None,
            "pipeline_run_id": None,
            "external_source_id": location.external_location_id,
            "location": f"SRID=4326;{location.geometry_wkt}",
            "textual_location": location.original_location_text,
            "administrative_area": None,
            "location_method": location.location_method,
            "confidence": location.confidence,
            "validation_status": location.review_status,
            "is_primary": True,
            "provenance": {
                **location.provenance,
                "synthetic": synthetic,
            },
        }
        for location in result.resolution.locations
        if location.geometry_type == "Point"
    ]
    relation_rows = [
        {
            "id": relation.relation_id,
            "project_a_id": relation.project_a_id,
            "project_b_id": relation.project_b_id,
            "geometry_a_id": relation.geometry_a_id,
            "geometry_b_id": relation.geometry_b_id,
            "pipeline_run_id": None,
            "feature_version": relation.feature_version,
            "relation_types": relation.relation_types,
            "intersection_area_m2": relation.intersection_area_m2,
            "union_area_m2": relation.union_area_m2,
            "overlap_ratio": relation.overlap_ratio,
            "hausdorff_distance_m": relation.hausdorff_distance_m,
            "minimum_distance_m": relation.minimum_distance_m,
            "shared_corridor_length_m": relation.shared_corridor_length_m,
            "semantic_similarity": None,
            "input_confidence": relation.input_confidence,
            "review_status": relation.review_status,
            "provenance": {
                **relation.evidence,
                "project_a_external_source_id": relation.project_a_external_source_id,
                "project_b_external_source_id": relation.project_b_external_source_id,
                "synthetic": synthetic,
            },
            "computed_at": computed_at,
        }
        for relation in result.relations
    ]
    unresolved_rows = [
        {
            "project_external_source_id": item.project_external_source_id,
            "external_location_id": item.external_location_id,
            "original_location_text": item.original_location_text,
            "reason": item.reason,
            "provenance": item.provenance,
        }
        for item in result.resolution.unresolved
    ]
    confidence_distribution = {
        level: sum(location.confidence == level for location in result.resolution.locations)
        for level in ("HIGH", "MEDIUM", "LOW")
    }
    summary = {
        "feature_version": result.config.feature_version,
        "location_resolution_version": result.resolution.resolution_version,
        "analysis_crs": result.config.analysis_crs,
        "synthetic": synthetic,
        "resolved_geometry_count": len(result.resolution.locations),
        "eligible_geometry_count": result.eligible_geometry_count,
        "unresolved_location_count": len(result.resolution.unresolved),
        "confidence_distribution": confidence_distribution,
        "candidate_pair_count": result.candidate_pair_count,
        "relation_count": len(result.relations),
        "relation_type_counts": {
            relation_type: sum(
                relation_type in relation.relation_types for relation in result.relations
            )
            for relation_type in (
                "high_overlap",
                "near_duplicate_footprint",
                "repeated_corridor",
                "nearby_project",
            )
        },
        "text_geocoding_performed": False,
        "rgs_calculated": False,
        "computed_at": computed_at,
    }

    bundles = (
        ("db_project_geometries.json", "groundtruth.project_geometries", geometry_rows),
        ("db_project_locations.json", "groundtruth.project_locations", point_rows),
        (
            "db_spatial_overlap_edges.json",
            "groundtruth.spatial_overlap_edges",
            relation_rows,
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
                "computed_at": computed_at,
                "rows": rows,
            },
        )
        paths.append(path)
    unresolved_path = output_dir / "unresolved_locations.json"
    _write(unresolved_path, unresolved_rows)
    paths.append(unresolved_path)
    summary_path = output_dir / "spatial_summary.json"
    _write(summary_path, summary)
    paths.append(summary_path)
    return tuple(paths)
