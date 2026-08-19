"""Satellite providers and bounded physical-change extraction."""

from groundtruth_analytics.satellite.earth_engine import EarthEngineSatelliteProvider
from groundtruth_analytics.satellite.models import (
    SatelliteConfig,
    SatelliteRequest,
    SatelliteResult,
)
from groundtruth_analytics.satellite.pipeline import analyze_satellite
from groundtruth_analytics.satellite.provider import (
    DemoSatelliteBackend,
    SatelliteBackend,
    SatelliteProvider,
)

__all__ = [
    "DemoSatelliteBackend",
    "EarthEngineSatelliteProvider",
    "SatelliteBackend",
    "SatelliteConfig",
    "SatelliteRequest",
    "SatelliteResult",
    "SatelliteProvider",
    "analyze_satellite",
]
