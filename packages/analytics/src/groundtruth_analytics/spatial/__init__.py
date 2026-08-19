"""Confidence-aware project location resolution and spatial mining."""

from groundtruth_analytics.spatial.mining import analyze_spatial_relations
from groundtruth_analytics.spatial.provider import (
    DemoLocationProvider,
    GeoJSONLocationProvider,
    LocationProvider,
)
from groundtruth_analytics.spatial.resolution import resolve_locations

__all__ = [
    "DemoLocationProvider",
    "GeoJSONLocationProvider",
    "LocationProvider",
    "analyze_spatial_relations",
    "resolve_locations",
]
