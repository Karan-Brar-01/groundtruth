"""Bounded calendar-period and AOI preparation helpers."""

from __future__ import annotations

from datetime import date
from typing import Any, cast

from pyproj import Transformer
from shapely.geometry import mapping, shape  # type: ignore[import-untyped]
from shapely.geometry.base import BaseGeometry  # type: ignore[import-untyped]
from shapely.ops import transform  # type: ignore[import-untyped]

from groundtruth_analytics.satellite.models import (
    CompositeCadence,
    CompositePeriod,
    PreparedAOI,
    SatelliteConfig,
    SatelliteRequest,
)


def _advance_month(value: date, months: int) -> date:
    month_index = value.year * 12 + value.month - 1 + months
    return date(month_index // 12, month_index % 12 + 1, 1)


def build_periods(
    start_date: date,
    end_date: date,
    cadence: CompositeCadence,
    config: SatelliteConfig,
) -> tuple[CompositePeriod, ...]:
    """Return clipped calendar composites using an exclusive request end date."""

    if end_date <= start_date:
        raise ValueError("Satellite end_date must be after start_date")
    if (end_date - start_date).days > config.max_window_days:
        raise ValueError(
            f"Satellite window exceeds configured {config.max_window_days}-day limit"
        )
    step = 1 if cadence == "monthly" else 3
    cursor = start_date
    periods: list[CompositePeriod] = []
    while cursor < end_date:
        next_boundary = _advance_month(date(cursor.year, cursor.month, 1), step)
        period_end = min(end_date, next_boundary)
        periods.append(CompositePeriod(start_date=cursor, end_date=period_end))
        if len(periods) > config.max_periods:
            raise ValueError(
                f"Satellite request exceeds configured {config.max_periods}-period limit"
            )
        cursor = period_end
    return tuple(periods)


def prepare_aoi(request: SatelliteRequest, config: SatelliteConfig) -> PreparedAOI:
    """Validate a reviewed source geometry and produce a bounded polygon AOI."""

    location = request.location
    if not location.automatic_analysis_eligible:
        raise ValueError("Project geometry is not eligible for automatic satellite analysis")
    if location.confidence not in {"HIGH", "MEDIUM"}:
        raise ValueError("Satellite analysis requires HIGH or MEDIUM location confidence")
    if location.review_status == "rejected":
        raise ValueError("Rejected project geometry cannot define a satellite AOI")

    geometry = shape(cast(dict[str, Any], location.geometry_geojson))
    if geometry.is_empty or not geometry.is_valid:
        raise ValueError("Project geometry is empty or invalid")

    to_analysis = Transformer.from_crs("EPSG:4326", config.analysis_crs, always_xy=True)
    to_wgs84 = Transformer.from_crs(config.analysis_crs, "EPSG:4326", always_xy=True)
    projected = cast(BaseGeometry, transform(to_analysis.transform, geometry))
    if "Point" in projected.geom_type:
        projected_aoi = projected.buffer(config.point_buffer_m)
        method = f"source_point_buffer_{config.point_buffer_m:g}m"
    elif "LineString" in projected.geom_type:
        projected_aoi = projected.buffer(config.line_buffer_m)
        method = f"source_line_buffer_{config.line_buffer_m:g}m"
    elif projected.geom_type in {"Polygon", "MultiPolygon"}:
        projected_aoi = projected
        method = "validated_source_footprint"
    else:
        raise ValueError(f"Unsupported project geometry type: {projected.geom_type}")

    area_m2 = float(projected_aoi.area)
    if area_m2 <= 0:
        raise ValueError("Project geometry produces a zero-area AOI")
    if area_m2 > config.max_aoi_area_km2 * 1_000_000:
        raise ValueError(
            f"Project AOI exceeds configured {config.max_aoi_area_km2:g} km2 limit"
        )
    wgs84_aoi = cast(BaseGeometry, transform(to_wgs84.transform, projected_aoi))
    return PreparedAOI(
        geometry_geojson=cast(dict[str, object], mapping(wgs84_aoi)),
        area_m2=area_m2,
        derivation_method=method,
        source_geometry_id=location.geometry_id,
        source_confidence=location.confidence,
    )
