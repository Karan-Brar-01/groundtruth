"""Database-ready aggregate satellite and physical-change artifacts."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from groundtruth_analytics.satellite.models import SatelliteResult


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_satellite_artifacts(
    result: SatelliteResult,
    output_dir: Path,
    computed_at: datetime,
) -> tuple[Path, ...]:
    """Persist aggregate numbers only; ephemeral thumbnail URLs are intentionally omitted."""

    observation_rows = [
        {
            "id": item.observation_id,
            "project_id": item.project_id,
            "pipeline_run_id": None,
            "provider_key": item.provider_key,
            "external_source_id": item.external_source_id,
            "observation_start": item.observation_start,
            "observation_end": item.observation_end,
            "feature_name": item.feature_name,
            "feature_value": item.feature_value,
            "quality_score": item.quality_score,
            "cloud_fraction": item.cloud_fraction,
            "coverage_fraction": item.coverage_fraction,
            "pipeline_version": item.pipeline_version,
            "provenance": {
                **item.provenance,
                "project_external_source_id": item.project_external_source_id,
                "synthetic": result.synthetic,
            },
        }
        for item in result.observations
    ]
    change_rows = [
        {
            "id": item.event_id,
            "project_id": item.project_id,
            "pipeline_run_id": None,
            "event_date": item.event_date,
            "event_type": item.event_type,
            "magnitude": item.magnitude,
            "confidence": item.confidence,
            "detection_method": item.detection_method,
            "pipeline_version": item.pipeline_version,
            "evidence": {
                **item.evidence,
                "feature_deltas": item.feature_deltas,
                "project_external_source_id": item.project_external_source_id,
                "synthetic": result.synthetic,
            },
        }
        for item in result.physical_changes
    ]
    summary = {
        "provider_key": result.provider_key,
        "pipeline_version": result.config.pipeline_version,
        "source_collection": result.config.source_collection,
        "synthetic": result.synthetic,
        "observation_count": len(result.observations),
        "physical_change_count": len(result.physical_changes),
        "skipped": [
            {
                "project_external_source_id": item.project_external_source_id,
                "reason": item.reason,
            }
            for item in result.skipped
        ],
        "thumbnail_count": len(result.thumbnails),
        "thumbnail_urls_persisted": False,
        "raw_imagery_stored": False,
        "rgs_calculated": False,
        "computed_at": computed_at,
    }
    bundles = (
        (
            "db_satellite_observations.json",
            "groundtruth.satellite_observations",
            observation_rows,
        ),
        (
            "db_physical_change_events.json",
            "groundtruth.physical_change_events",
            change_rows,
        ),
    )
    paths: list[Path] = []
    for filename, table, rows in bundles:
        path = output_dir / filename
        _write(
            path,
            {
                "table": table,
                "pipeline_version": result.config.pipeline_version,
                "computed_at": computed_at,
                "rows": rows,
            },
        )
        paths.append(path)
    summary_path = output_dir / "satellite_summary.json"
    _write(summary_path, summary)
    paths.append(summary_path)
    return tuple(paths)
