"""Satellite provider contract and deterministic credential-free implementation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol, cast

from groundtruth_analytics.satellite.models import (
    CompositePeriod,
    CompositeSample,
    PreparedAOI,
    SatelliteRequest,
)


class SatelliteBackend(Protocol):
    """Narrow boundary around a remote aggregate-computation service."""

    @property
    def provider_key(self) -> str: ...

    def initialize(self) -> None: ...

    def composite(
        self,
        request: SatelliteRequest,
        aoi: PreparedAOI,
        period: CompositePeriod,
    ) -> CompositeSample | None: ...

    def thumbnail_url(
        self,
        request: SatelliteRequest,
        aoi: PreparedAOI,
        period: CompositePeriod,
        dimensions: int,
    ) -> str: ...


# Public domain name retained alongside the narrower implementation-oriented name.
SatelliteProvider = SatelliteBackend


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[5]


class DemoSatelliteBackend:
    """Read deterministic aggregate observations without external credentials."""

    provider_key = "demo-satellite-fixture"

    def __init__(self, fixture_path: Path | None = None) -> None:
        self._fixture_path = fixture_path or (
            _repository_root() / "fixtures/demo/satellite-observations.json"
        )
        payload = json.loads(self._fixture_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("synthetic") is not True:
            raise ValueError("Demo satellite fixture must be explicitly synthetic")
        rows = payload.get("composites")
        if not isinstance(rows, list):
            raise ValueError("Demo satellite fixture requires composites")
        self._rows = cast(list[dict[str, object]], rows)

    def initialize(self) -> None:
        return None

    def composite(
        self,
        request: SatelliteRequest,
        aoi: PreparedAOI,
        period: CompositePeriod,
    ) -> CompositeSample | None:
        del aoi
        matching = [
            row
            for row in self._rows
            if row.get("projectId") == request.location.project_external_source_id
            and isinstance(row.get("startDate"), str)
            and isinstance(row.get("endDate"), str)
            and str(row["startDate"]) >= period.start_date.isoformat()
            and str(row["endDate"]) <= period.end_date.isoformat()
        ]
        if not matching:
            return None
        feature_sets: list[dict[str, object]] = []
        for row in matching:
            features = row.get("features")
            if not isinstance(features, dict):
                raise ValueError("Demo satellite composite requires features")
            feature_sets.append(cast(dict[str, object], features))
        common_names = set.intersection(*(set(values) for values in feature_sets))
        scenes = [int(cast(int, row["sceneCount"])) for row in matching]
        scene_count = sum(scenes)
        cloud_fraction = sum(
            float(cast(float, row["cloudFraction"])) * count
            for row, count in zip(matching, scenes, strict=True)
        ) / scene_count
        return CompositeSample(
            period=period,
            scene_count=scene_count,
            features={
                name: sum(
                    float(cast(Any, values[name])) for values in feature_sets
                )
                / len(feature_sets)
                for name in common_names
            },
            cloud_fraction=cloud_fraction,
            coverage_fraction=sum(
                float(cast(float, row["coverageFraction"])) for row in matching
            )
            / len(matching),
            provenance={
                "source": self._fixture_path.resolve().as_uri(),
                "classification": "synthetic",
                "source_composite_count": len(matching),
            },
        )

    def thumbnail_url(
        self,
        request: SatelliteRequest,
        aoi: PreparedAOI,
        period: CompositePeriod,
        dimensions: int,
    ) -> str:
        del request, aoi, period, dimensions
        raise RuntimeError("Demo satellite provider does not invent remote thumbnail URLs")
