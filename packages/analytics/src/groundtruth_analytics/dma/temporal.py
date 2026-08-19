"""Robust physical time-series normalization, change points, and unlabeled clustering."""

from __future__ import annotations

import math
import warnings
from dataclasses import replace
from datetime import date
from statistics import median
from typing import cast

import numpy as np
from numpy.typing import NDArray
from sklearn.cluster import KMeans  # type: ignore[import-untyped]

from groundtruth_analytics.dma.models import (
    ChangePoint,
    ClusterInterpretation,
    NormalizedObservation,
    PhysicalDevelopmentSignature,
    ProjectPhysicalSeries,
    TemporalMiningConfig,
    TemporalMiningResult,
)
from groundtruth_analytics.identifiers import stable_analysis_id

_SIGNATURE_FIELDS = (
    "first_activity_offset_norm",
    "activity_magnitude",
    "activity_duration_fraction",
    "meaningful_change_fraction",
    "pre_start_change",
    "change_during_execution",
    "post_completion_change",
    "peak_activity",
)


def _robust_location_scale(values: list[float]) -> tuple[float, float]:
    center = float(median(values))
    deviations = [abs(value - center) for value in values]
    mad = float(median(deviations))
    scale = 1.4826 * mad
    if scale <= 1e-12:
        ordered = sorted(values)
        lower = ordered[len(ordered) // 4]
        upper = ordered[(3 * len(ordered)) // 4]
        scale = (upper - lower) / 1.349
    return center, scale if scale > 1e-12 else 1.0


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _normalize_observations(
    series: tuple[ProjectPhysicalSeries, ...], config: TemporalMiningConfig
) -> tuple[
    dict[str, tuple[NormalizedObservation, ...]], dict[str, dict[str, float]]
]:
    distributions: dict[str, list[float]] = {name: [] for name in config.feature_names}
    for project in series:
        for observation in project.observations:
            for name in config.feature_names:
                value = observation.features.get(name)
                if value is not None and math.isfinite(value):
                    distributions[name].append(value)
    missing = [name for name, values in distributions.items() if not values]
    if missing:
        raise ValueError(f"Satellite series has no usable values for: {', '.join(missing)}")

    normalization: dict[str, dict[str, float]] = {}
    for name, feature_values in distributions.items():
        center, scale = _robust_location_scale(feature_values)
        normalization[name] = {"median": center, "robust_scale": scale}

    normalized: dict[str, tuple[NormalizedObservation, ...]] = {}
    for project in series:
        ordered = sorted(
            project.observations,
            key=lambda item: (item.period_start, item.period_end),
        )
        if len(ordered) < 3:
            raise ValueError(
                f"Project {project.project_external_source_id} requires at least three observations"
            )
        if len({item.period_start for item in ordered}) != len(ordered):
            raise ValueError(
                f"Project {project.project_external_source_id} has duplicate observation periods"
            )
        rows: list[NormalizedObservation] = []
        for observation in ordered:
            if not 0 <= observation.quality_score <= 1:
                raise ValueError("Satellite observation quality must be within [0, 1]")
            normalized_values: dict[str, float] = {}
            for name in config.feature_names:
                value = observation.features.get(name)
                if value is None or not math.isfinite(value):
                    raise ValueError(
                        f"Project {project.project_external_source_id} is missing finite {name}"
                    )
                parameters = normalization[name]
                normalized_values[name] = _clamp(
                    (value - parameters["median"]) / parameters["robust_scale"],
                    -8.0,
                    8.0,
                )
            rows.append(
                NormalizedObservation(
                    period_start=observation.period_start,
                    period_end=observation.period_end,
                    normalized_features=normalized_values,
                    quality_score=observation.quality_score,
                )
            )
        normalized[project.project_id] = tuple(rows)
    return normalized, normalization


def _project_change_points(
    observations: tuple[NormalizedObservation, ...], config: TemporalMiningConfig
) -> tuple[tuple[ChangePoint, ...], float]:
    provisional: list[tuple[date, float, dict[str, float], float]] = []
    for previous, current in zip(observations[:-1], observations[1:], strict=True):
        deltas = {
            name: current.normalized_features[name] - previous.normalized_features[name]
            for name in config.feature_names
        }
        quality = min(previous.quality_score, current.quality_score)
        magnitude = math.sqrt(
            sum(value * value for value in deltas.values()) / len(config.feature_names)
        ) * quality
        provisional.append((current.period_start, magnitude, deltas, quality))

    magnitudes = [item[1] for item in provisional]
    center = float(median(magnitudes))
    mad = float(median(abs(value - center) for value in magnitudes))
    threshold = max(
        config.minimum_change_magnitude,
        center + config.change_mad_multiplier * 1.4826 * mad,
    )
    points = tuple(
        ChangePoint(
            event_date=event_date,
            magnitude=magnitude,
            threshold=threshold,
            meaningful=magnitude >= threshold,
            feature_deltas=deltas,
            quality_score=quality,
        )
        for event_date, magnitude, deltas, quality in provisional
    )
    return points, threshold


def _fraction_in_window(
    points: tuple[ChangePoint, ...],
    start: date | None,
    end: date | None,
    predicate: str,
) -> float | None:
    if start is None:
        return None
    total = sum(point.magnitude for point in points)
    if total <= 1e-12:
        return 0.0
    if predicate == "before":
        selected = sum(point.magnitude for point in points if point.event_date < start)
    elif predicate == "during":
        selected = sum(
            point.magnitude
            for point in points
            if point.event_date >= start and (end is None or point.event_date <= end)
        )
    elif predicate == "after":
        if end is None:
            return None
        selected = sum(point.magnitude for point in points if point.event_date > end)
    else:
        raise ValueError(f"Unsupported temporal window predicate: {predicate}")
    return selected / total


def _signature(
    project: ProjectPhysicalSeries,
    observations: tuple[NormalizedObservation, ...],
    config: TemporalMiningConfig,
) -> PhysicalDevelopmentSignature:
    points, threshold = _project_change_points(observations, config)
    meaningful = tuple(point for point in points if point.meaningful)
    major = max(points, key=lambda item: (item.magnitude, item.event_date))
    peak = major
    first = meaningful[0] if meaningful else None
    active_threshold = peak.magnitude * config.active_fraction_of_peak
    active = tuple(point for point in points if point.magnitude >= active_threshold)
    duration = (active[-1].event_date - active[0].event_date).days if len(active) >= 2 else 0

    stabilization = None
    peak_index = points.index(peak)
    for index in range(peak_index + 1, len(points) - config.stabilization_periods + 1):
        window = points[index : index + config.stabilization_periods]
        if all(point.magnitude < threshold for point in window):
            stabilization = window[0].event_date
            break

    total_magnitude = sum(point.magnitude for point in points)
    elapsed_days = max(1, (observations[-1].period_end - observations[0].period_start).days)
    pre_start = _fraction_in_window(
        points, project.administrative_start, project.administrative_end, "before"
    )
    during = _fraction_in_window(
        points, project.administrative_start, project.administrative_end, "during"
    )
    after = _fraction_in_window(
        points, project.administrative_start, project.administrative_end, "after"
    )
    offset = (
        (first.event_date - project.administrative_start).days
        if first is not None and project.administrative_start is not None
        else None
    )
    vector = {
        "first_activity_offset_norm": _clamp((offset or 0) / 365.0, -1.0, 1.0),
        "activity_magnitude": total_magnitude,
        "activity_duration_fraction": duration / elapsed_days,
        "meaningful_change_fraction": len(meaningful) / max(1, len(points)),
        "pre_start_change": pre_start or 0.0,
        "change_during_execution": during or 0.0,
        "post_completion_change": after or 0.0,
        "peak_activity": peak.magnitude,
    }
    return PhysicalDevelopmentSignature(
        feature_id=str(
            stable_analysis_id(
                "temporal-feature", config.feature_version, project.project_external_source_id
            )
        ),
        project_id=project.project_id,
        project_external_source_id=project.project_external_source_id,
        feature_version=config.feature_version,
        normalization_version=config.normalization_version,
        normalized_observations=observations,
        change_points=points,
        first_meaningful_change_at=first.event_date if first else None,
        major_change_point_at=major.event_date,
        peak_activity_at=peak.event_date,
        stabilization_at=stabilization,
        activity_start_offset_days=offset,
        activity_magnitude=total_magnitude,
        activity_duration_days=duration,
        change_point_count=len(meaningful),
        change_during_execution=during,
        pre_start_change=pre_start,
        post_completion_change=after,
        signature_vector=vector,
        cluster_id=None,
        cluster_distance=None,
        provenance={
            **project.provenance,
            "change_threshold": threshold,
            "change_mad_multiplier": config.change_mad_multiplier,
            "quality_weighted": True,
            "administrative_and_physical_streams_kept_separate": True,
        },
    )


def _cluster(
    signatures: tuple[PhysicalDevelopmentSignature, ...], config: TemporalMiningConfig
) -> tuple[
    tuple[PhysicalDevelopmentSignature, ...],
    tuple[ClusterInterpretation, ...],
    dict[str, dict[str, float]],
]:
    if len(signatures) < 2:
        return signatures, (), {}
    columns: dict[str, list[float]] = {
        name: [item.signature_vector[name] for item in signatures]
        for name in _SIGNATURE_FIELDS
    }
    parameters: dict[str, dict[str, float]] = {}
    normalized_columns: list[list[float]] = []
    for name in _SIGNATURE_FIELDS:
        center, scale = _robust_location_scale(columns[name])
        parameters[name] = {"median": center, "robust_scale": scale}
        normalized_columns.append(
            [_clamp((value - center) / scale, -8.0, 8.0) for value in columns[name]]
        )
    matrix = np.asarray(normalized_columns, dtype=np.float64).T
    cluster_count = min(config.cluster_count, len(signatures))
    model = KMeans(
        n_clusters=cluster_count,
        random_state=config.cluster_random_state,
        n_init=config.cluster_n_init,
        algorithm="lloyd",
    )
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="Could not find the number of physical cores",
            category=UserWarning,
        )
        labels = cast(NDArray[np.int32], model.fit_predict(matrix))

    members_by_label: dict[int, list[int]] = {}
    for index, label in enumerate(labels):
        members_by_label.setdefault(int(label), []).append(index)
    cluster_ids = {
        label: str(
            stable_analysis_id(
                "physical-signature-cluster",
                config.clustering_version,
                ":".join(sorted(signatures[index].project_id for index in indices)),
            )
        )
        for label, indices in members_by_label.items()
    }
    assigned: list[PhysicalDevelopmentSignature] = []
    for index, signature in enumerate(signatures):
        label = int(labels[index])
        distance = float(np.linalg.norm(matrix[index] - model.cluster_centers_[label]))
        assigned.append(
            replace(
                signature,
                cluster_id=cluster_ids[label],
                cluster_distance=distance,
                provenance={
                    **signature.provenance,
                    "clustering_version": config.clustering_version,
                    "cluster_label_preassigned": False,
                },
            )
        )

    interpretations: list[ClusterInterpretation] = []
    for label, indices in sorted(members_by_label.items()):
        deviations = {
            name: float(model.cluster_centers_[label][position])
            for position, name in enumerate(_SIGNATURE_FIELDS)
        }
        strongest = sorted(deviations.items(), key=lambda item: (-abs(item[1]), item[0]))[:2]
        clauses = [_interpret_deviation(name, value) for name, value in strongest]
        cluster_id = cluster_ids[label]
        interpretations.append(
            ClusterInterpretation(
                interpretation_id=str(
                    stable_analysis_id(
                        "cluster-interpretation",
                        config.interpretation_version,
                        cluster_id,
                    )
                ),
                cluster_id=cluster_id,
                clustering_version=config.clustering_version,
                interpretation_version=config.interpretation_version,
                member_project_ids=tuple(sorted(signatures[index].project_id for index in indices)),
                summary="; ".join(clauses) + ".",
                comparative_evidence={
                    "robust_standardized_centroid": deviations,
                    "comparison": "within-run cohort median",
                    "generated_after_clustering": True,
                    "preassigned_archetype": False,
                },
            )
        )
    return tuple(assigned), tuple(interpretations), parameters


def _interpret_deviation(name: str, value: float) -> str:
    direction = "higher" if value >= 0 else "lower"
    phrases = {
        "first_activity_offset_norm": (
            "observed activity starts later"
            if value >= 0
            else "observed activity starts earlier"
        ),
        "activity_magnitude": f"cumulative detected change is {direction}",
        "activity_duration_fraction": f"detected activity duration is {direction}",
        "meaningful_change_fraction": f"meaningful-change frequency is {direction}",
        "pre_start_change": f"pre-start change share is {direction}",
        "change_during_execution": f"execution-window change share is {direction}",
        "post_completion_change": f"post-completion change share is {direction}",
        "peak_activity": f"peak detected change is {direction}",
    }
    return f"{phrases[name]} relative to the analyzed cohort"


def analyze_physical_development(
    series: tuple[ProjectPhysicalSeries, ...],
    config: TemporalMiningConfig | None = None,
) -> TemporalMiningResult:
    """Analyze physical signatures without assigning predefined cluster meanings."""

    selected = config or TemporalMiningConfig()
    if not series:
        return TemporalMiningResult(selected, (), (), {})
    ids = [item.project_id for item in series]
    if len(ids) != len(set(ids)):
        raise ValueError("Physical series contains duplicate project IDs")
    normalized, observation_parameters = _normalize_observations(series, selected)
    signatures = tuple(
        _signature(project, normalized[project.project_id], selected)
        for project in sorted(series, key=lambda item: item.project_external_source_id)
    )
    assigned, interpretations, signature_parameters = _cluster(signatures, selected)
    return TemporalMiningResult(
        config=selected,
        signatures=assigned,
        interpretations=interpretations,
        cohort_normalization={
            **{f"observation:{key}": value for key, value in observation_parameters.items()},
            **{f"signature:{key}": value for key, value in signature_parameters.items()},
        },
    )
