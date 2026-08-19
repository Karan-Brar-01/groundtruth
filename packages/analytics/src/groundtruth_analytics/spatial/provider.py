"""Location-provider boundary and deterministic GeoJSON implementation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol, cast

from groundtruth_analytics.spatial.models import LocationObservation, LocationReviewStatus


class LocationProvider(Protocol):
    @property
    def provider_key(self) -> str: ...

    def observations(self) -> tuple[LocationObservation, ...]: ...


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[5]


def _required_string(properties: dict[str, object], key: str) -> str:
    value = properties.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"GeoJSON feature requires non-empty properties.{key}")
    return value


class GeoJSONLocationProvider:
    """Read explicit GeoJSON geometries; no address or region geocoding occurs."""

    def __init__(
        self,
        source_path: Path,
        *,
        provider_key: str = "geojson-project-geometry",
        require_synthetic: bool = False,
    ) -> None:
        self._source_path = source_path
        self._provider_key = provider_key
        self._require_synthetic = require_synthetic

    @property
    def provider_key(self) -> str:
        return self._provider_key

    def observations(self) -> tuple[LocationObservation, ...]:
        payload = json.loads(self._source_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
            raise ValueError("Location fixture must be a GeoJSON FeatureCollection")
        if self._require_synthetic and payload.get("synthetic") is not True:
            raise ValueError("Demo location fixture must be explicitly synthetic")
        features = payload.get("features")
        if not isinstance(features, list):
            raise ValueError("Location fixture requires a features array")

        observations: list[LocationObservation] = []
        for index, value in enumerate(features):
            if not isinstance(value, dict) or value.get("type") != "Feature":
                raise ValueError(f"Feature {index} must be a GeoJSON Feature")
            properties_value = value.get("properties")
            if not isinstance(properties_value, dict):
                raise ValueError(f"Feature {index} requires properties")
            properties = cast(dict[str, object], properties_value)
            review_status = _required_string(properties, "reviewStatus")
            if review_status not in {
                "unverified",
                "validated",
                "rejected",
                "manually_corrected",
            }:
                raise ValueError(f"Feature {index} has invalid review status")
            geometry_value = value.get("geometry")
            geometry = (
                cast(dict[str, object], geometry_value)
                if isinstance(geometry_value, dict)
                else None
            )
            external_location_id = _required_string(properties, "externalLocationId")
            observations.append(
                LocationObservation(
                    external_location_id=external_location_id,
                    project_external_source_id=_required_string(properties, "projectId"),
                    geometry_geojson=geometry,
                    geometry_source=_required_string(properties, "geometrySource"),
                    location_method=_required_string(properties, "locationMethod"),
                    original_location_text=_required_string(
                        properties, "originalLocationText"
                    ),
                    review_status=cast(LocationReviewStatus, review_status),
                    provenance={
                        "provider_key": self.provider_key,
                        "source_url": self._source_path.resolve().as_uri(),
                        "feature_index": index,
                        "synthetic": True,
                    },
                )
            )
        return tuple(observations)


class DemoLocationProvider(GeoJSONLocationProvider):
    """Read the deterministic synthetic geometry fixture."""

    def __init__(self, fixture_path: Path | None = None) -> None:
        super().__init__(
            fixture_path
            or _repository_root() / "fixtures/demo/project-geometries.json",
            provider_key="demo-project-geometry",
            require_synthetic=True,
        )
