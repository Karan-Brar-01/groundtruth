"""Provider-neutral satellite observation and physical-change models."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from groundtruth_analytics.spatial.models import ResolvedProjectLocation

CompositeCadence = Literal["monthly", "quarterly"]


@dataclass(frozen=True, slots=True)
class SatelliteConfig:
    """Conservative resource and quality limits for aggregate extraction."""

    pipeline_version: str = "sentinel-2-physical-features-v1"
    source_collection: str = "COPERNICUS/S2_SR_HARMONIZED"
    cloud_collection: str = "COPERNICUS/S2_CLOUD_PROBABILITY"
    cadence: CompositeCadence = "monthly"
    max_projects: int = 3
    max_window_days: int = 366
    max_periods: int = 12
    max_aoi_area_km2: float = 250.0
    analysis_crs: str = "EPSG:32721"
    point_buffer_m: float = 250.0
    line_buffer_m: float = 100.0
    scale_m: int = 20
    max_pixels: int = 2_000_000
    scene_cloud_percentage_max: float = 80.0
    cloud_probability_threshold: float = 40.0
    minimum_coverage_fraction: float = 0.20
    physical_change_threshold: float = 0.12
    thumbnail_enabled: bool = False
    thumbnail_dimensions: int = 384
    max_thumbnails: int = 2

    def __post_init__(self) -> None:
        if self.max_projects < 1 or self.max_periods < 1 or self.max_window_days < 1:
            raise ValueError("Satellite project, period, and window limits must be positive")
        if self.max_aoi_area_km2 <= 0 or self.scale_m <= 0 or self.max_pixels < 1:
            raise ValueError("Satellite AOI and reduction limits must be positive")
        if self.point_buffer_m <= 0 or self.line_buffer_m <= 0:
            raise ValueError("Satellite point and line buffers must be positive")
        fractions = (
            self.scene_cloud_percentage_max / 100,
            self.cloud_probability_threshold / 100,
            self.minimum_coverage_fraction,
            self.physical_change_threshold,
        )
        if any(not 0 <= value <= 1 for value in fractions):
            raise ValueError("Satellite quality thresholds must be within [0, 1]")
        if self.thumbnail_dimensions < 64 or self.thumbnail_dimensions > 512:
            raise ValueError("Thumbnail dimensions must be between 64 and 512")
        if self.max_thumbnails < 0 or self.max_thumbnails > 2:
            raise ValueError("max_thumbnails must be between 0 and 2")


@dataclass(frozen=True, slots=True)
class SatelliteRequest:
    location: ResolvedProjectLocation
    start_date: date
    end_date: date
    cadence: CompositeCadence | None = None


@dataclass(frozen=True, slots=True)
class CompositePeriod:
    start_date: date
    end_date: date


@dataclass(frozen=True, slots=True)
class PreparedAOI:
    geometry_geojson: dict[str, object]
    area_m2: float
    derivation_method: str
    source_geometry_id: str
    source_confidence: str


@dataclass(frozen=True, slots=True)
class CompositeSample:
    """Small aggregate returned by a satellite backend; never raw pixels."""

    period: CompositePeriod
    scene_count: int
    features: Mapping[str, float | None]
    cloud_fraction: float | None
    coverage_fraction: float
    provenance: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SatelliteObservation:
    observation_id: str
    project_id: str
    project_external_source_id: str
    provider_key: str
    external_source_id: str
    observation_start: date
    observation_end: date
    feature_name: str
    feature_value: float
    quality_score: float
    cloud_fraction: float | None
    coverage_fraction: float
    pipeline_version: str
    provenance: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class PhysicalChangePoint:
    event_id: str
    project_id: str
    project_external_source_id: str
    event_date: date
    event_type: Literal["spectral_change"]
    magnitude: float
    confidence: float
    detection_method: str
    pipeline_version: str
    feature_deltas: Mapping[str, float]
    evidence: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ThumbnailReference:
    project_external_source_id: str
    period: CompositePeriod
    url: str
    ephemeral: Literal[True] = True


@dataclass(frozen=True, slots=True)
class SkippedSatelliteRequest:
    project_external_source_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class SatelliteResult:
    provider_key: str
    config: SatelliteConfig
    observations: tuple[SatelliteObservation, ...]
    physical_changes: tuple[PhysicalChangePoint, ...]
    thumbnails: tuple[ThumbnailReference, ...]
    skipped: tuple[SkippedSatelliteRequest, ...]
    synthetic: bool
