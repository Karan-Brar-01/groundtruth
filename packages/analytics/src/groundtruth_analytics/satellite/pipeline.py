"""Bounded provider-neutral satellite and physical-change pipeline."""

from __future__ import annotations

import math
from datetime import date

from groundtruth_analytics.identifiers import stable_analysis_id
from groundtruth_analytics.satellite.models import (
    CompositeSample,
    PhysicalChangePoint,
    SatelliteConfig,
    SatelliteObservation,
    SatelliteRequest,
    SatelliteResult,
    SkippedSatelliteRequest,
    ThumbnailReference,
)
from groundtruth_analytics.satellite.periods import build_periods, prepare_aoi
from groundtruth_analytics.satellite.provider import SatelliteBackend

_CHANGE_FEATURES = ("ndvi_mean", "ndwi_mean", "ndbi_mean")


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _quality(sample: CompositeSample) -> float:
    cloud_quality = 1.0 - (sample.cloud_fraction or 0.0)
    return _clamp(sample.coverage_fraction * cloud_quality)


def _observations(
    request: SatelliteRequest,
    sample: CompositeSample,
    provider_key: str,
    config: SatelliteConfig,
    aoi_provenance: dict[str, object],
) -> tuple[SatelliteObservation, ...]:
    rows: list[SatelliteObservation] = []
    for feature_name, feature_value in sorted(sample.features.items()):
        if feature_value is None or not math.isfinite(feature_value):
            continue
        identity = ":".join(
            (
                request.location.project_id,
                provider_key,
                sample.period.start_date.isoformat(),
                sample.period.end_date.isoformat(),
                feature_name,
            )
        )
        rows.append(
            SatelliteObservation(
                observation_id=str(
                    stable_analysis_id("satellite-observation", config.pipeline_version, identity)
                ),
                project_id=request.location.project_id,
                project_external_source_id=request.location.project_external_source_id,
                provider_key=provider_key,
                external_source_id=identity,
                observation_start=sample.period.start_date,
                observation_end=sample.period.end_date,
                feature_name=feature_name,
                feature_value=feature_value,
                quality_score=_quality(sample),
                cloud_fraction=sample.cloud_fraction,
                coverage_fraction=sample.coverage_fraction,
                pipeline_version=config.pipeline_version,
                provenance={
                    **sample.provenance,
                    **aoi_provenance,
                    "scene_count": sample.scene_count,
                    "quality_formula": "coverage_fraction * (1 - scene_cloud_fraction)",
                    "raw_imagery_stored": False,
                },
            )
        )
    return tuple(rows)


def _physical_changes(
    observations: tuple[SatelliteObservation, ...], config: SatelliteConfig
) -> tuple[PhysicalChangePoint, ...]:
    projects: dict[
        str, dict[tuple[date, date], dict[str, SatelliteObservation]]
    ] = {}
    for observation in observations:
        period = (observation.observation_start, observation.observation_end)
        projects.setdefault(observation.project_id, {}).setdefault(period, {})[
            observation.feature_name
        ] = observation

    changes: list[PhysicalChangePoint] = []
    for project_id, periods in sorted(projects.items()):
        ordered = sorted(periods.items())
        for (_, previous), ((_, current_end), current) in zip(ordered, ordered[1:], strict=False):
            if not all(name in previous and name in current for name in _CHANGE_FEATURES):
                continue
            deltas = {
                name: current[name].feature_value - previous[name].feature_value
                for name in _CHANGE_FEATURES
            }
            magnitude = math.sqrt(sum(value * value for value in deltas.values()) / len(deltas))
            if magnitude < config.physical_change_threshold:
                continue
            confidence = min(
                *(previous[name].quality_score for name in _CHANGE_FEATURES),
                *(current[name].quality_score for name in _CHANGE_FEATURES),
            )
            project_external_id = current[_CHANGE_FEATURES[0]].project_external_source_id
            identity = f"{project_id}:{current_end.isoformat()}:spectral_change"
            changes.append(
                PhysicalChangePoint(
                    event_id=str(
                        stable_analysis_id("physical-change", config.pipeline_version, identity)
                    ),
                    project_id=project_id,
                    project_external_source_id=project_external_id,
                    event_date=current_end,
                    event_type="spectral_change",
                    magnitude=magnitude,
                    confidence=confidence,
                    detection_method="consecutive_composite_spectral_delta_rms",
                    pipeline_version=config.pipeline_version,
                    feature_deltas=deltas,
                    evidence={
                        "feature_names": _CHANGE_FEATURES,
                        "threshold": config.physical_change_threshold,
                        "interpretation": (
                            "Remote-sensing change signal for review; not a legal finding"
                        ),
                    },
                )
            )
    return tuple(changes)


def analyze_satellite(
    requests: tuple[SatelliteRequest, ...],
    backend: SatelliteBackend,
    config: SatelliteConfig | None = None,
    *,
    synthetic: bool = False,
) -> SatelliteResult:
    """Extract aggregate features for a small, bounded request set."""

    active_config = config or SatelliteConfig()
    if len(requests) > active_config.max_projects:
        raise ValueError(
            f"Satellite batch exceeds configured {active_config.max_projects}-project limit"
        )
    backend.initialize()
    observations: list[SatelliteObservation] = []
    thumbnails: list[ThumbnailReference] = []
    skipped: list[SkippedSatelliteRequest] = []

    for request in sorted(requests, key=lambda value: value.location.project_external_source_id):
        project_external_id = request.location.project_external_source_id
        try:
            aoi = prepare_aoi(request, active_config)
            periods = build_periods(
                request.start_date,
                request.end_date,
                request.cadence or active_config.cadence,
                active_config,
            )
        except ValueError as error:
            skipped.append(SkippedSatelliteRequest(project_external_id, str(error)))
            continue

        for period in periods:
            sample = backend.composite(request, aoi, period)
            if sample is None:
                skipped.append(
                    SkippedSatelliteRequest(
                        project_external_id,
                        f"NO_USABLE_SCENES:{period.start_date}:{period.end_date}",
                    )
                )
                continue
            if sample.coverage_fraction < active_config.minimum_coverage_fraction:
                skipped.append(
                    SkippedSatelliteRequest(
                        project_external_id,
                        f"INSUFFICIENT_COVERAGE:{period.start_date}:{sample.coverage_fraction:.3f}",
                    )
                )
                continue
            observations.extend(
                _observations(
                    request,
                    sample,
                    backend.provider_key,
                    active_config,
                    {
                        "aoi_source_geometry_id": aoi.source_geometry_id,
                        "aoi_source_confidence": aoi.source_confidence,
                        "aoi_derivation_method": aoi.derivation_method,
                        "aoi_area_m2": round(aoi.area_m2, 3),
                    },
                )
            )
            if (
                active_config.thumbnail_enabled
                and len(thumbnails) < active_config.max_thumbnails
            ):
                thumbnails.append(
                    ThumbnailReference(
                        project_external_source_id=project_external_id,
                        period=period,
                        url=backend.thumbnail_url(
                            request,
                            aoi,
                            period,
                            active_config.thumbnail_dimensions,
                        ),
                    )
                )

    normalized_observations = tuple(observations)
    return SatelliteResult(
        provider_key=backend.provider_key,
        config=active_config,
        observations=normalized_observations,
        physical_changes=_physical_changes(normalized_observations, active_config),
        thumbnails=tuple(thumbnails),
        skipped=tuple(skipped),
        synthetic=synthetic,
    )
