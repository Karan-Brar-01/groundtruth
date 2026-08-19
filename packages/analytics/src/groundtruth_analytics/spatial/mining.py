"""Interpretable spatial relations over explicit HIGH/MEDIUM project geometries."""

from __future__ import annotations

from typing import Any, cast

from pyproj import Transformer
from shapely.geometry import shape  # type: ignore[import-untyped]
from shapely.geometry.base import BaseGeometry  # type: ignore[import-untyped]
from shapely.ops import transform  # type: ignore[import-untyped]
from shapely.strtree import STRtree  # type: ignore[import-untyped]

from groundtruth_analytics.identifiers import stable_analysis_id
from groundtruth_analytics.spatial.models import (
    LocationConfidence,
    LocationResolutionResult,
    ResolvedProjectLocation,
    SpatialAnalysisResult,
    SpatialConfig,
    SpatialRelation,
    SpatialRelationType,
)


def _projected_geometry(
    location: ResolvedProjectLocation, transformer: Transformer
) -> BaseGeometry:
    source = shape(cast(dict[str, Any], location.geometry_geojson))
    return transform(transformer.transform, source)


def _minimum_confidence(
    first: LocationConfidence, second: LocationConfidence
) -> LocationConfidence:
    rank = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
    return first if rank[first] <= rank[second] else second


def _candidate_pairs(
    geometries: tuple[BaseGeometry, ...], maximum_distance_m: float
) -> tuple[tuple[int, int], ...]:
    """Use an R-tree envelope query before exact pair metrics."""

    tree = STRtree(geometries)
    pairs: set[tuple[int, int]] = set()
    for index, geometry in enumerate(geometries):
        for match in tree.query(geometry.buffer(maximum_distance_m)):
            other = int(match)
            if other > index:
                pairs.add((index, other))
    return tuple(sorted(pairs))


def _area_overlap(first: BaseGeometry, second: BaseGeometry) -> tuple[float, float, float]:
    intersection_area = float(first.intersection(second).area)
    union_area = float(first.union(second).area)
    ratio = intersection_area / union_area if union_area else 0.0
    return intersection_area, union_area, ratio


def analyze_spatial_relations(
    resolution: LocationResolutionResult,
    config: SpatialConfig | None = None,
) -> SpatialAnalysisResult:
    """Detect review-worthy spatial relations without semantic or RGS fusion."""

    selected = config or SpatialConfig(
        location_resolution_version=resolution.resolution_version
    )
    eligible = tuple(
        sorted(
            (
                location
                for location in resolution.locations
                if location.automatic_analysis_eligible
            ),
            key=lambda location: location.project_id,
        )
    )
    transformer = Transformer.from_crs("EPSG:4326", selected.analysis_crs, always_xy=True)
    projected = tuple(_projected_geometry(location, transformer) for location in eligible)
    candidates = _candidate_pairs(projected, selected.nearby_distance_m)
    relations: list[SpatialRelation] = []

    for first_index, second_index in candidates:
        first_location = eligible[first_index]
        second_location = eligible[second_index]
        first = projected[first_index]
        second = projected[second_index]
        minimum_distance = float(first.distance(second))
        hausdorff = float(first.hausdorff_distance(second))
        relation_types: list[SpatialRelationType] = []
        intersection_area: float | None = None
        union_area: float | None = None
        overlap_ratio = 0.0
        shared_corridor_length: float | None = None

        polygon_pair = first.geom_type in {"Polygon", "MultiPolygon"} and second.geom_type in {
            "Polygon",
            "MultiPolygon",
        }
        line_pair = first.geom_type in {"LineString", "MultiLineString"} and second.geom_type in {
            "LineString",
            "MultiLineString",
        }
        if polygon_pair:
            intersection_area, union_area, overlap_ratio = _area_overlap(first, second)
            if overlap_ratio >= selected.high_overlap_ratio:
                relation_types.append("high_overlap")
            if (
                overlap_ratio >= selected.near_duplicate_overlap_ratio
                and hausdorff <= selected.near_duplicate_hausdorff_m
            ):
                relation_types.append("near_duplicate_footprint")
        elif line_pair:
            first_buffer = first.buffer(selected.corridor_buffer_m)
            second_buffer = second.buffer(selected.corridor_buffer_m)
            intersection_area, union_area, overlap_ratio = _area_overlap(
                first_buffer, second_buffer
            )
            maximum_length = max(first.length, second.length)
            length_similarity = (
                min(first.length, second.length) / maximum_length if maximum_length else 0.0
            )
            if (
                overlap_ratio >= selected.corridor_overlap_ratio
                and hausdorff <= selected.corridor_hausdorff_m
                and length_similarity >= selected.corridor_length_similarity
            ):
                relation_types.append("repeated_corridor")
                shared_corridor_length = float(min(first.length, second.length) * overlap_ratio)

        if 0 < minimum_distance <= selected.nearby_distance_m:
            relation_types.append("nearby_project")
        if not relation_types:
            continue

        first_project_id, second_project_id = first_location.project_id, second_location.project_id
        relation_id = str(
            stable_analysis_id(
                "spatial-relation",
                selected.feature_version,
                f"{first_project_id}:{second_project_id}",
            )
        )
        relations.append(
            SpatialRelation(
                relation_id=relation_id,
                project_a_id=first_project_id,
                project_b_id=second_project_id,
                project_a_external_source_id=first_location.project_external_source_id,
                project_b_external_source_id=second_location.project_external_source_id,
                geometry_a_id=first_location.geometry_id,
                geometry_b_id=second_location.geometry_id,
                feature_version=selected.feature_version,
                relation_types=tuple(relation_types),
                intersection_area_m2=(
                    round(intersection_area, 3) if intersection_area is not None else None
                ),
                union_area_m2=round(union_area, 3) if union_area is not None else None,
                overlap_ratio=round(overlap_ratio, 6),
                hausdorff_distance_m=round(hausdorff, 3),
                minimum_distance_m=round(minimum_distance, 3),
                shared_corridor_length_m=(
                    round(shared_corridor_length, 3)
                    if shared_corridor_length is not None
                    else None
                ),
                semantic_similarity=None,
                input_confidence=_minimum_confidence(
                    first_location.confidence, second_location.confidence
                ),
                review_status="unreviewed",
                evidence={
                    "analysis_crs": selected.analysis_crs,
                    "geometry_a_type": first.geom_type,
                    "geometry_b_type": second.geom_type,
                    "location_resolution_version": resolution.resolution_version,
                    "semantic_similarity_computed": False,
                    "ordinary_proximity_requires_context": True,
                },
            )
        )

    return SpatialAnalysisResult(
        config=selected,
        resolution=resolution,
        relations=tuple(relations),
        candidate_pair_count=len(candidates),
        eligible_geometry_count=len(eligible),
    )
