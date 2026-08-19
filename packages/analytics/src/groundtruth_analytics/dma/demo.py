"""Deterministic multi-view demo inputs for DMA evaluation and artifacts."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import cast

from groundtruth_analytics.dma.models import (
    PhysicalSeriesObservation,
    ProjectPhysicalSeries,
)
from groundtruth_analytics.identifiers import stable_provider_id
from groundtruth_analytics.procurement.models import NormalizedProcurement


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[5]


def _shift_month(value: date, offset: int) -> date:
    month_index = value.year * 12 + value.month - 1 + offset
    return date(month_index // 12, month_index % 12 + 1, 1)


def demo_physical_series(
    records: tuple[NormalizedProcurement, ...], fixture_path: Path | None = None
) -> tuple[ProjectPhysicalSeries, ...]:
    """Expand compact activity profiles into deterministic satellite feature observations."""

    path = fixture_path or _repository_root() / "fixtures/demo/dma-physical-profiles.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("synthetic") is not True:
        raise ValueError("DMA physical profile fixture must be explicitly synthetic")
    offsets_value = payload.get("periodOffsetsMonths")
    profiles_value = payload.get("profiles")
    if not isinstance(offsets_value, list) or not isinstance(profiles_value, list):
        raise ValueError("DMA physical profile fixture requires offsets and profiles")
    offsets = tuple(int(value) for value in offsets_value)
    profiles: dict[str, tuple[float, ...]] = {}
    for profile in cast(list[dict[str, object]], profiles_value):
        project_id = profile.get("projectId")
        activity_value = profile.get("activity")
        if not isinstance(project_id, str) or not isinstance(activity_value, list):
            raise ValueError("Each DMA profile requires projectId and activity")
        if not all(isinstance(value, int | float) for value in activity_value):
            raise ValueError(f"DMA profile {project_id} activity must be numeric")
        profiles[project_id] = tuple(float(value) for value in activity_value)
    records_by_id = {record.external_source_id: record for record in records}
    if set(profiles) != set(records_by_id):
        raise ValueError("DMA profile project IDs must exactly match normalized demo records")

    result: list[ProjectPhysicalSeries] = []
    for external_id in sorted(profiles):
        record = records_by_id[external_id]
        contract = record.contracts[0]
        if contract.execution_start_at is None:
            raise ValueError(f"DMA demo record {external_id} requires execution start")
        start = contract.execution_start_at.date()
        end = (
            contract.planned_completion_at.date()
            if contract.planned_completion_at is not None
            else None
        )
        activity = profiles[external_id]
        if len(activity) != len(offsets):
            raise ValueError(f"DMA profile {external_id} length does not match period offsets")
        cumulative = 0.0
        observations: list[PhysicalSeriesObservation] = []
        for index, (offset, increment) in enumerate(zip(offsets, activity, strict=True)):
            cumulative = min(1.0, cumulative + increment)
            period_start = _shift_month(start, offset)
            period_end = _shift_month(start, offset + 1)
            observations.append(
                PhysicalSeriesObservation(
                    period_start=period_start,
                    period_end=period_end,
                    features={
                        "ndvi_mean": 0.62 - 0.30 * cumulative,
                        "ndwi_mean": 0.12 - 0.12 * cumulative,
                        "ndbi_mean": -0.22 + 0.42 * cumulative,
                        "brightness_mean": 0.20 + 0.16 * cumulative,
                    },
                    quality_score=0.90 + (index % 3) * 0.02,
                    provenance={
                        "source": path.resolve().as_uri(),
                        "synthetic": True,
                        "profile_increment": increment,
                    },
                )
            )
        result.append(
            ProjectPhysicalSeries(
                project_id=str(stable_provider_id("project", external_id)),
                project_external_source_id=external_id,
                administrative_start=start,
                administrative_end=end,
                observations=tuple(observations),
                provenance={
                    "source": path.resolve().as_uri(),
                    "synthetic": True,
                    "administrative_source": record.provenance.source_url,
                },
            )
        )
    return tuple(result)


def inject_pre_start_physical_change(
    series: tuple[ProjectPhysicalSeries, ...], target_external_id: str
) -> tuple[ProjectPhysicalSeries, ...]:
    """Inject a known synthetic pre-start spectral shift for recovery evaluation only."""

    injected: list[ProjectPhysicalSeries] = []
    found = False
    for project in series:
        if project.project_external_source_id != target_external_id:
            injected.append(project)
            continue
        found = True
        observations: list[PhysicalSeriesObservation] = []
        for index, observation in enumerate(project.observations):
            if index == 0:
                observations.append(observation)
                continue
            shifted = {
                "ndvi_mean": observation.features["ndvi_mean"] - 0.42,
                "ndwi_mean": observation.features["ndwi_mean"] - 0.20,
                "ndbi_mean": observation.features["ndbi_mean"] + 0.58,
                "brightness_mean": observation.features["brightness_mean"] + 0.26,
            }
            observations.append(
                replace(
                    observation,
                    features=shifted,
                    provenance={
                        **observation.provenance,
                        "synthetic_injection": "pre_start_spectral_shift",
                    },
                )
            )
        injected.append(
            replace(
                project,
                observations=tuple(observations),
                provenance={
                    **project.provenance,
                    "synthetic_injection": "pre_start_spectral_shift",
                },
            )
        )
    if not found:
        raise ValueError(f"Synthetic injection target does not exist: {target_external_id}")
    return tuple(injected)
