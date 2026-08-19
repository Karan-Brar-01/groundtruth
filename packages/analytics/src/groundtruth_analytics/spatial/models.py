"""Provider-neutral location and spatial-evidence models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

LocationConfidence = Literal["HIGH", "MEDIUM", "LOW"]
LocationReviewStatus = Literal["unverified", "validated", "rejected", "manually_corrected"]
SpatialRelationType = Literal[
    "high_overlap",
    "near_duplicate_footprint",
    "repeated_corridor",
    "nearby_project",
]


@dataclass(frozen=True, slots=True)
class LocationObservation:
    external_location_id: str
    project_external_source_id: str
    geometry_geojson: dict[str, object] | None
    geometry_source: str
    location_method: str
    original_location_text: str
    review_status: LocationReviewStatus
    provenance: dict[str, object]


@dataclass(frozen=True, slots=True)
class ResolvedProjectLocation:
    location_id: str
    geometry_id: str
    project_id: str
    project_external_source_id: str
    external_location_id: str
    geometry_geojson: dict[str, object]
    geometry_wkt: str
    geometry_type: str
    geometry_source: str
    location_method: str
    confidence: LocationConfidence
    original_location_text: str
    review_status: LocationReviewStatus
    automatic_analysis_eligible: bool
    provenance: dict[str, object]


@dataclass(frozen=True, slots=True)
class UnresolvedLocation:
    project_external_source_id: str
    external_location_id: str
    original_location_text: str
    reason: str
    provenance: dict[str, object]


@dataclass(frozen=True, slots=True)
class LocationResolutionResult:
    resolution_version: str
    locations: tuple[ResolvedProjectLocation, ...]
    unresolved: tuple[UnresolvedLocation, ...]


@dataclass(frozen=True, slots=True)
class SpatialConfig:
    feature_version: str = "spatial-features-v1"
    location_resolution_version: str = "location-resolution-v1"
    analysis_crs: str = "EPSG:32721"
    nearby_distance_m: float = 2_000.0
    high_overlap_ratio: float = 0.6
    near_duplicate_overlap_ratio: float = 0.8
    near_duplicate_hausdorff_m: float = 150.0
    corridor_buffer_m: float = 150.0
    corridor_overlap_ratio: float = 0.5
    corridor_hausdorff_m: float = 250.0
    corridor_length_similarity: float = 0.75

    def __post_init__(self) -> None:
        if self.nearby_distance_m <= 0 or self.corridor_buffer_m <= 0:
            raise ValueError("Spatial distances must be positive")
        ratios = (
            self.high_overlap_ratio,
            self.near_duplicate_overlap_ratio,
            self.corridor_overlap_ratio,
            self.corridor_length_similarity,
        )
        if any(not 0 <= value <= 1 for value in ratios):
            raise ValueError("Spatial ratio thresholds must be within [0, 1]")
        if self.near_duplicate_overlap_ratio < self.high_overlap_ratio:
            raise ValueError("Near-duplicate overlap must be at least the high-overlap threshold")


@dataclass(frozen=True, slots=True)
class SpatialRelation:
    relation_id: str
    project_a_id: str
    project_b_id: str
    project_a_external_source_id: str
    project_b_external_source_id: str
    geometry_a_id: str
    geometry_b_id: str
    feature_version: str
    relation_types: tuple[SpatialRelationType, ...]
    intersection_area_m2: float | None
    union_area_m2: float | None
    overlap_ratio: float
    hausdorff_distance_m: float
    minimum_distance_m: float
    shared_corridor_length_m: float | None
    semantic_similarity: None
    input_confidence: LocationConfidence
    review_status: Literal["unreviewed"]
    evidence: dict[str, object]


@dataclass(frozen=True, slots=True)
class SpatialAnalysisResult:
    config: SpatialConfig
    resolution: LocationResolutionResult
    relations: tuple[SpatialRelation, ...]
    candidate_pair_count: int
    eligible_geometry_count: int
