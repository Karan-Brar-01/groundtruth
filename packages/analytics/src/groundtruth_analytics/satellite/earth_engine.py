"""Lazy Google Earth Engine adapter for bounded Sentinel-2 aggregate features."""

from __future__ import annotations

import importlib
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, cast

from groundtruth_analytics.satellite.models import (
    CompositePeriod,
    CompositeSample,
    PreparedAOI,
    SatelliteConfig,
    SatelliteRequest,
)


class EarthEngineConfigurationError(RuntimeError):
    """Raised when explicit Earth Engine configuration is missing or inconsistent."""


class EarthEngineDependencyError(RuntimeError):
    """Raised when the optional Earth Engine SDK is not installed."""


@dataclass(frozen=True, slots=True)
class EarthEngineSettings:
    project: str | None
    service_account: str | None = None
    credentials_path: Path | None = None

    @property
    def configured(self) -> bool:
        return bool(self.project)

    @classmethod
    def from_environment(
        cls, environment: Mapping[str, str] | None = None
    ) -> EarthEngineSettings:
        values = environment if environment is not None else os.environ
        project = values.get("EARTH_ENGINE_PROJECT", "").strip() or None
        service_account = values.get("EARTH_ENGINE_SERVICE_ACCOUNT", "").strip() or None
        credentials = values.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
        credentials_path = Path(credentials).expanduser() if credentials else None
        if service_account and credentials_path is None:
            raise EarthEngineConfigurationError(
                "EARTH_ENGINE_SERVICE_ACCOUNT requires GOOGLE_APPLICATION_CREDENTIALS"
            )
        return cls(
            project=project,
            service_account=service_account,
            credentials_path=credentials_path,
        )


class EarthEngineBackend:
    """Compute small per-AOI aggregates; no imagery is downloaded or persisted."""

    provider_key = "google-earth-engine"

    def __init__(
        self,
        settings: EarthEngineSettings,
        config: SatelliteConfig | None = None,
        *,
        ee_module: ModuleType | Any | None = None,
    ) -> None:
        self.settings = settings
        self.config = config or SatelliteConfig()
        self._ee: Any | None = ee_module
        self._initialized = False

    def initialize(self) -> None:
        if self._initialized:
            return
        if not self.settings.project:
            raise EarthEngineConfigurationError(
                "EARTH_ENGINE_PROJECT is required for live satellite extraction"
            )
        if self._ee is None:
            try:
                self._ee = importlib.import_module("ee")
            except ModuleNotFoundError as error:
                raise EarthEngineDependencyError(
                    "Install the optional SDK with: uv sync --project packages/analytics "
                    "--all-groups --extra earth-engine"
                ) from error

        credentials: object | None = None
        if self.settings.credentials_path is not None:
            if not self.settings.credentials_path.is_file():
                raise EarthEngineConfigurationError(
                    "GOOGLE_APPLICATION_CREDENTIALS does not point to a readable file"
                )
            if not self.settings.service_account:
                raise EarthEngineConfigurationError(
                    "EARTH_ENGINE_SERVICE_ACCOUNT is required with an explicit key file"
                )
            credentials = self._ee.ServiceAccountCredentials(
                self.settings.service_account,
                str(self.settings.credentials_path),
            )
        self._ee.Initialize(credentials=credentials, project=self.settings.project)
        self._initialized = True

    def _collection(
        self, aoi_geometry: Any, period: CompositePeriod
    ) -> Any:
        if self._ee is None:
            raise EarthEngineConfigurationError("Earth Engine has not been initialized")
        ee = self._ee
        surface_reflectance = (
            ee.ImageCollection(self.config.source_collection)
            .filterBounds(aoi_geometry)
            .filterDate(period.start_date.isoformat(), period.end_date.isoformat())
            .filter(
                ee.Filter.lte(
                    "CLOUDY_PIXEL_PERCENTAGE",
                    self.config.scene_cloud_percentage_max,
                )
            )
        )
        cloud_probability = (
            ee.ImageCollection(self.config.cloud_collection)
            .filterBounds(aoi_geometry)
            .filterDate(period.start_date.isoformat(), period.end_date.isoformat())
        )
        joined = ee.Join.saveFirst("groundtruth_cloud_probability").apply(
            primary=surface_reflectance,
            secondary=cloud_probability,
            condition=ee.Filter.equals(
                leftField="system:index",
                rightField="system:index",
            ),
        )
        return ee.ImageCollection(joined).filter(
            ee.Filter.notNull(["groundtruth_cloud_probability"])
        )

    def _masked_composite(self, collection: Any) -> Any:
        if self._ee is None:
            raise EarthEngineConfigurationError("Earth Engine has not been initialized")
        ee = self._ee

        def mask_scene(image_value: object) -> Any:
            image = ee.Image(image_value)
            cloud = ee.Image(image.get("groundtruth_cloud_probability")).select(
                "probability"
            )
            scl = image.select("SCL")
            quality_mask = (
                cloud.lt(self.config.cloud_probability_threshold)
                .And(scl.neq(1))
                .And(scl.neq(3))
                .And(scl.neq(8))
                .And(scl.neq(9))
                .And(scl.neq(10))
                .And(scl.neq(11))
            )
            return (
                image.select(["B2", "B3", "B4", "B8", "B11"])
                .multiply(0.0001)
                .updateMask(quality_mask)
                .copyProperties(image, ["system:time_start", "CLOUDY_PIXEL_PERCENTAGE"])
            )

        return collection.map(mask_scene).median()

    def composite(
        self,
        request: SatelliteRequest,
        aoi: PreparedAOI,
        period: CompositePeriod,
    ) -> CompositeSample | None:
        del request
        self.initialize()
        if self._ee is None:
            raise EarthEngineConfigurationError("Earth Engine has not been initialized")
        ee = self._ee
        geometry = ee.Geometry(aoi.geometry_geojson)
        collection = self._collection(geometry, period)
        scene_count = int(collection.size().getInfo())
        if scene_count == 0:
            return None

        composite = self._masked_composite(collection)
        ndvi = composite.normalizedDifference(["B8", "B4"]).rename("ndvi_mean")
        ndwi = composite.normalizedDifference(["B3", "B8"]).rename("ndwi_mean")
        ndbi = composite.normalizedDifference(["B11", "B8"]).rename("ndbi_mean")
        brightness = (
            composite.select("B2")
            .add(composite.select("B3"))
            .add(composite.select("B4"))
            .add(composite.select("B8"))
            .divide(4)
            .rename("brightness_mean")
        )
        valid_fraction = (
            ee.Image.constant(1)
            .updateMask(composite.select("B4").mask())
            .unmask(0)
            .rename("coverage_fraction")
        )
        aggregate = ee.Image.cat([ndvi, ndwi, ndbi, brightness, valid_fraction])
        values = cast(
            dict[str, Any],
            aggregate.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=geometry,
                scale=self.config.scale_m,
                maxPixels=self.config.max_pixels,
                bestEffort=False,
            ).getInfo(),
        )
        coverage = float(values.pop("coverage_fraction", 0.0) or 0.0)
        scene_cloud_percentage: Any = collection.aggregate_mean(
            "CLOUDY_PIXEL_PERCENTAGE"
        ).getInfo()
        cloud_fraction = (
            float(scene_cloud_percentage) / 100
            if scene_cloud_percentage is not None
            else None
        )
        features = {
            name: (float(value) if value is not None else None)
            for name, value in values.items()
        }
        return CompositeSample(
            period=period,
            scene_count=scene_count,
            features=features,
            cloud_fraction=cloud_fraction,
            coverage_fraction=max(0.0, min(1.0, coverage)),
            provenance={
                "source_collection": self.config.source_collection,
                "cloud_collection": self.config.cloud_collection,
                "composite": "median",
                "reflectance_scale": 0.0001,
                "cloud_probability_threshold": self.config.cloud_probability_threshold,
                "scene_cloud_percentage_max": self.config.scene_cloud_percentage_max,
                "quality_mask": "cloud_probability + Sentinel-2 SCL exclusions",
                "reduction_scale_m": self.config.scale_m,
                "cloud_fraction_scope": "mean scene metadata, not AOI pixel fraction",
                "raw_imagery_stored": False,
            },
        )

    def thumbnail_url(
        self,
        request: SatelliteRequest,
        aoi: PreparedAOI,
        period: CompositePeriod,
        dimensions: int,
    ) -> str:
        del request
        self.initialize()
        if self._ee is None:
            raise EarthEngineConfigurationError("Earth Engine has not been initialized")
        geometry = self._ee.Geometry(aoi.geometry_geojson)
        collection = self._collection(geometry, period)
        composite = self._masked_composite(collection)
        return str(
            composite.select(["B4", "B3", "B2"]).getThumbURL(
                {
                    "region": geometry,
                    "dimensions": dimensions,
                    "format": "png",
                    "min": 0.0,
                    "max": 0.3,
                }
            )
        )


EarthEngineSatelliteProvider = EarthEngineBackend
