"""Conservative location resolution with explicit confidence handling."""

from __future__ import annotations

from typing import Any, cast

from shapely.geometry import mapping, shape  # type: ignore[import-untyped]
from shapely.geometry.base import BaseGeometry  # type: ignore[import-untyped]

from groundtruth_analytics.identifiers import stable_analysis_id, stable_provider_id
from groundtruth_analytics.spatial.models import (
    LocationConfidence,
    LocationObservation,
    LocationResolutionResult,
    ResolvedProjectLocation,
    UnresolvedLocation,
)

_HIGH_METHODS = {
    "authoritative_cadastral_footprint",
    "manual_validated_geometry",
    "source_gps",
    "surveyed_project_footprint",
}
_MEDIUM_METHODS = {
    "approximate_corridor",
    "source_digitized_alignment",
    "source_digitized_footprint",
    "source_supplied_map_geometry",
}
_LOW_METHODS = {"coarse_source_geometry", "source_region_boundary"}


def confidence_for_method(method: str) -> LocationConfidence:
    if method in _HIGH_METHODS:
        return "HIGH"
    if method in _MEDIUM_METHODS:
        return "MEDIUM"
    if method in _LOW_METHODS:
        return "LOW"
    return "LOW"


def _valid_wgs84_bounds(geometry: BaseGeometry) -> bool:
    minimum_x, minimum_y, maximum_x, maximum_y = geometry.bounds
    return (
        -180 <= minimum_x <= 180
        and -180 <= maximum_x <= 180
        and -90 <= minimum_y <= 90
        and -90 <= maximum_y <= 90
    )


def resolve_locations(
    observations: tuple[LocationObservation, ...],
    *,
    resolution_version: str = "location-resolution-v1",
) -> LocationResolutionResult:
    """Resolve only supplied geometries; text without geometry remains unresolved."""

    resolved: list[ResolvedProjectLocation] = []
    unresolved: list[UnresolvedLocation] = []
    seen_projects: set[str] = set()
    for observation in sorted(
        observations,
        key=lambda item: (item.project_external_source_id, item.external_location_id),
    ):
        if observation.project_external_source_id in seen_projects:
            unresolved.append(
                UnresolvedLocation(
                    project_external_source_id=observation.project_external_source_id,
                    external_location_id=observation.external_location_id,
                    original_location_text=observation.original_location_text,
                    reason="MULTIPLE_GEOMETRIES_REQUIRE_MANUAL_PRIMARY_SELECTION",
                    provenance=observation.provenance,
                )
            )
            continue
        if observation.geometry_geojson is None:
            unresolved.append(
                UnresolvedLocation(
                    project_external_source_id=observation.project_external_source_id,
                    external_location_id=observation.external_location_id,
                    original_location_text=observation.original_location_text,
                    reason="MISSING_SOURCE_GEOMETRY_NO_TEXT_GEOCODING",
                    provenance=observation.provenance,
                )
            )
            continue
        try:
            geometry = shape(cast(dict[str, Any], observation.geometry_geojson))
        except (TypeError, ValueError, KeyError) as error:
            unresolved.append(
                UnresolvedLocation(
                    project_external_source_id=observation.project_external_source_id,
                    external_location_id=observation.external_location_id,
                    original_location_text=observation.original_location_text,
                    reason=f"INVALID_SOURCE_GEOMETRY:{type(error).__name__}",
                    provenance=observation.provenance,
                )
            )
            continue
        if geometry.is_empty or not geometry.is_valid or not _valid_wgs84_bounds(geometry):
            unresolved.append(
                UnresolvedLocation(
                    project_external_source_id=observation.project_external_source_id,
                    external_location_id=observation.external_location_id,
                    original_location_text=observation.original_location_text,
                    reason="INVALID_OR_OUT_OF_RANGE_SOURCE_GEOMETRY",
                    provenance=observation.provenance,
                )
            )
            continue

        confidence = confidence_for_method(observation.location_method)
        project_id = str(
            stable_provider_id("project", observation.project_external_source_id)
        )
        identity = f"{observation.project_external_source_id}:{observation.external_location_id}"
        mapped = cast(dict[str, object], mapping(geometry))
        resolved.append(
            ResolvedProjectLocation(
                location_id=str(
                    stable_analysis_id("project-location", resolution_version, identity)
                ),
                geometry_id=str(
                    stable_analysis_id("project-geometry", resolution_version, identity)
                ),
                project_id=project_id,
                project_external_source_id=observation.project_external_source_id,
                external_location_id=observation.external_location_id,
                geometry_geojson=mapped,
                geometry_wkt=geometry.wkt,
                geometry_type=geometry.geom_type,
                geometry_source=observation.geometry_source,
                location_method=observation.location_method,
                confidence=confidence,
                original_location_text=observation.original_location_text,
                review_status=observation.review_status,
                automatic_analysis_eligible=(
                    confidence in {"HIGH", "MEDIUM"}
                    and observation.review_status != "rejected"
                ),
                provenance={
                    **observation.provenance,
                    "resolution_version": resolution_version,
                    "confidence_rule": f"method:{observation.location_method}",
                    "text_geocoding_performed": False,
                },
            )
        )
        seen_projects.add(observation.project_external_source_id)

    return LocationResolutionResult(
        resolution_version=resolution_version,
        locations=tuple(resolved),
        unresolved=tuple(unresolved),
    )
