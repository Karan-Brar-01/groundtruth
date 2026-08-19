"""Deterministic demo provider retained for credential-free web development."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, TypeGuard, cast

from groundtruth_analytics.models import DemoProject, EvidenceComponents, ReviewStatus
from groundtruth_analytics.procurement.provider import ProcurementProvider
from groundtruth_analytics.satellite.provider import SatelliteBackend, SatelliteProvider

JsonObject = Mapping[str, Any]

__all__ = [
    "DemoProcurementProvider",
    "ProcurementProvider",
    "SatelliteBackend",
    "SatelliteProvider",
]


def _is_review_status(value: object) -> TypeGuard[ReviewStatus]:
    return value in {"low-review-priority", "review", "high-priority-review"}


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[4]


class DemoProcurementProvider:
    """Reads the shared synthetic fixture without external calls."""

    def __init__(self, fixture_path: Path | None = None) -> None:
        self._fixture_path = fixture_path or _repository_root() / "fixtures/demo/projects.json"

    def fetch(self) -> Iterable[JsonObject]:
        payload = json.loads(self._fixture_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("synthetic") is not True:
            raise ValueError("Demo fixture must be an explicitly synthetic object")
        projects = payload.get("projects")
        if not isinstance(projects, list):
            raise ValueError("Demo fixture projects must be a list")
        return cast(list[JsonObject], projects)

    def validate(self, record: JsonObject) -> tuple[bool, tuple[str, ...]]:
        required = {
            "id",
            "name",
            "department",
            "contractor",
            "contractValueUsd",
            "rgs",
            "status",
            "pattern",
            "coordinates",
            "components",
            "reason",
        }
        errors = [f"missing:{key}" for key in sorted(required - record.keys())]
        rgs = record.get("rgs")
        if not isinstance(rgs, int) or not 0 <= rgs <= 100:
            errors.append("invalid:rgs")
        coordinates = record.get("coordinates")
        if not (
            isinstance(coordinates, list)
            and len(coordinates) == 2
            and all(isinstance(value, int | float) for value in coordinates)
        ):
            errors.append("invalid:coordinates")
        if not _is_review_status(record.get("status")):
            errors.append("invalid:status")
        return not errors, tuple(errors)

    def normalize(self, record: JsonObject) -> DemoProject:
        valid, errors = self.validate(record)
        if not valid:
            raise ValueError(f"Invalid demo record: {', '.join(errors)}")

        components = cast(JsonObject, record["components"])
        coordinates = cast(list[float], record["coordinates"])
        status = record["status"]
        if not _is_review_status(status):
            raise ValueError("Invalid review status")

        return DemoProject(
            id=str(record["id"]),
            name=str(record["name"]),
            department=str(record["department"]),
            contractor=str(record["contractor"]),
            contract_value_usd=int(record["contractValueUsd"]),
            rgs=int(record["rgs"]),
            status=status,
            pattern=str(record["pattern"]),
            coordinates=(float(coordinates[0]), float(coordinates[1])),
            components=EvidenceComponents(
                procurement=int(components["procurement"]),
                network=int(components["network"]),
                temporal=int(components["temporal"]),
                physical=int(components["physical"]),
                spatial=int(components["spatial"]),
            ),
            reason=str(record["reason"]),
        )

    def normalized_projects(self) -> tuple[DemoProject, ...]:
        return tuple(self.normalize(record) for record in self.fetch())

    def provenance(self) -> Mapping[str, str]:
        return {
            "provider": "demo",
            "source": str(self._fixture_path),
            "classification": "synthetic",
            "schema_version": "1.0.0",
        }
