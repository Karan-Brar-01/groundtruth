from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from groundtruth_analytics.satellite.artifacts import write_satellite_artifacts
from groundtruth_analytics.satellite.earth_engine import (
    EarthEngineBackend,
    EarthEngineConfigurationError,
    EarthEngineSettings,
)
from groundtruth_analytics.satellite.models import SatelliteConfig, SatelliteRequest
from groundtruth_analytics.satellite.periods import build_periods, prepare_aoi
from groundtruth_analytics.satellite.pipeline import analyze_satellite
from groundtruth_analytics.satellite.provider import DemoSatelliteBackend
from groundtruth_analytics.spatial.models import ResolvedProjectLocation
from groundtruth_analytics.spatial.provider import DemoLocationProvider
from groundtruth_analytics.spatial.resolution import resolve_locations


def _location(project_external_id: str) -> ResolvedProjectLocation:
    resolution = resolve_locations(DemoLocationProvider().observations())
    return next(
        item
        for item in resolution.locations
        if item.project_external_source_id == project_external_id
    )


def test_calendar_periods_are_clipped_and_bounded() -> None:
    config = SatelliteConfig(max_periods=6)

    monthly = build_periods(date(2024, 1, 15), date(2024, 4, 10), "monthly", config)
    quarterly = build_periods(date(2024, 1, 15), date(2024, 7, 1), "quarterly", config)

    assert [(item.start_date, item.end_date) for item in monthly] == [
        (date(2024, 1, 15), date(2024, 2, 1)),
        (date(2024, 2, 1), date(2024, 3, 1)),
        (date(2024, 3, 1), date(2024, 4, 1)),
        (date(2024, 4, 1), date(2024, 4, 10)),
    ]
    assert [(item.start_date, item.end_date) for item in quarterly] == [
        (date(2024, 1, 15), date(2024, 4, 1)),
        (date(2024, 4, 1), date(2024, 7, 1)),
    ]
    with pytest.raises(ValueError, match="window exceeds"):
        build_periods(date(2023, 1, 1), date(2025, 1, 1), "monthly", config)


def test_aoi_uses_validated_geometry_and_rejects_low_confidence() -> None:
    point = _location("demo-py-001")
    point_request = SatelliteRequest(point, date(2024, 1, 1), date(2024, 2, 1))
    aoi = prepare_aoi(point_request, SatelliteConfig())

    assert aoi.geometry_geojson["type"] == "Polygon"
    assert aoi.derivation_method == "source_point_buffer_250m"
    assert 190_000 < aoi.area_m2 < 200_000

    low = _location("demo-py-007")
    with pytest.raises(ValueError, match="not eligible"):
        prepare_aoi(
            SatelliteRequest(low, date(2024, 1, 1), date(2024, 2, 1)),
            SatelliteConfig(),
        )


def test_demo_satellite_pipeline_is_deterministic_and_detects_change() -> None:
    requests = tuple(
        SatelliteRequest(
            _location(project_id),
            date(2024, 1, 1),
            date(2024, 5, 1),
        )
        for project_id in ("demo-py-001", "demo-py-003")
    )
    first = analyze_satellite(requests, DemoSatelliteBackend(), synthetic=True)
    second = analyze_satellite(requests, DemoSatelliteBackend(), synthetic=True)

    assert first == second
    assert len(first.observations) == 32
    assert len(first.physical_changes) == 1
    change = first.physical_changes[0]
    assert change.project_external_source_id == "demo-py-001"
    assert change.event_type == "spectral_change"
    assert change.magnitude > 0.25
    assert all(item.provenance["classification"] == "synthetic" for item in first.observations)
    assert first.thumbnails == ()


def test_demo_backend_supports_quarterly_composites() -> None:
    request = SatelliteRequest(
        _location("demo-py-001"),
        date(2024, 1, 1),
        date(2024, 4, 1),
        cadence="quarterly",
    )
    result = analyze_satellite((request,), DemoSatelliteBackend(), synthetic=True)

    assert len(result.observations) == 4
    assert {item.observation_start for item in result.observations} == {date(2024, 1, 1)}
    assert {item.observation_end for item in result.observations} == {date(2024, 4, 1)}
    assert all(item.provenance["source_composite_count"] == 3 for item in result.observations)


def test_low_coverage_is_skipped_without_fake_observations() -> None:
    request = SatelliteRequest(
        _location("demo-py-001"),
        date(2024, 1, 1),
        date(2024, 2, 1),
    )
    result = analyze_satellite(
        (request,),
        DemoSatelliteBackend(),
        SatelliteConfig(minimum_coverage_fraction=0.95),
        synthetic=True,
    )

    assert result.observations == ()
    assert result.skipped[0].reason.startswith("INSUFFICIENT_COVERAGE")


def test_satellite_artifacts_match_existing_canonical_tables(tmp_path: Path) -> None:
    request = SatelliteRequest(
        _location("demo-py-001"),
        date(2024, 1, 1),
        date(2024, 5, 1),
    )
    result = analyze_satellite((request,), DemoSatelliteBackend(), synthetic=True)
    paths = write_satellite_artifacts(
        result,
        tmp_path,
        datetime(2025, 1, 1, tzinfo=UTC),
    )

    assert len(paths) == 3
    observations = json.loads(
        (tmp_path / "db_satellite_observations.json").read_text(encoding="utf-8")
    )
    assert observations["table"] == "groundtruth.satellite_observations"
    assert all(
        row["pipeline_version"] == result.config.pipeline_version
        for row in observations["rows"]
    )
    assert all(
        row["provenance"]["raw_imagery_stored"] is False
        for row in observations["rows"]
    )
    summary = json.loads((tmp_path / "satellite_summary.json").read_text(encoding="utf-8"))
    assert summary["thumbnail_urls_persisted"] is False
    assert summary["raw_imagery_stored"] is False
    assert summary["rgs_calculated"] is False


def test_earth_engine_settings_and_initialization_are_explicit(tmp_path: Path) -> None:
    class FakeEE:
        def __init__(self) -> None:
            self.initialized: tuple[object | None, str] | None = None

        def ServiceAccountCredentials(self, account: str, path: str) -> tuple[str, str]:
            return account, path

        def Initialize(self, *, credentials: object | None, project: str) -> None:
            self.initialized = credentials, project

    assert EarthEngineSettings.from_environment({}).configured is False
    with pytest.raises(EarthEngineConfigurationError, match="requires"):
        EarthEngineSettings.from_environment({"EARTH_ENGINE_SERVICE_ACCOUNT": "batch@example"})

    key_path = tmp_path / "service-account.json"
    key_path.write_text("{}", encoding="utf-8")
    settings = EarthEngineSettings.from_environment(
        {
            "EARTH_ENGINE_PROJECT": "example-project",
            "EARTH_ENGINE_SERVICE_ACCOUNT": "batch@example.test",
            "GOOGLE_APPLICATION_CREDENTIALS": str(key_path),
        }
    )
    fake = FakeEE()
    backend = EarthEngineBackend(settings, ee_module=fake)
    backend.initialize()
    backend.initialize()

    assert fake.initialized == (
        ("batch@example.test", str(key_path)),
        "example-project",
    )


def test_request_limit_prevents_unbounded_live_work() -> None:
    location = _location("demo-py-001")
    request = SatelliteRequest(location, date(2024, 1, 1), date(2024, 2, 1))
    with pytest.raises(ValueError, match="3-project limit"):
        analyze_satellite((request, request, request, request), DemoSatelliteBackend())


@pytest.mark.earth_engine
def test_live_earth_engine_initialization_when_explicitly_configured() -> None:
    settings = EarthEngineSettings.from_environment()
    if not settings.configured:
        pytest.skip("EARTH_ENGINE_PROJECT is not configured; live integration skipped")
    pytest.importorskip("ee", reason="earthengine-api optional dependency is not installed")
    EarthEngineBackend(settings).initialize()
