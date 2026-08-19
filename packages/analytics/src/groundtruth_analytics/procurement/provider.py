"""Provider contract for procurement sources."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from groundtruth_analytics.procurement.input import LoadedInput
from groundtruth_analytics.procurement.models import (
    NormalizationOutcome,
    RawProcurementRecord,
    ValidationIssue,
)


class ProcurementProvider(Protocol):
    """Isolates a source schema from canonical downstream models."""

    provider_key: str

    def extract(self, source: LoadedInput) -> Iterable[RawProcurementRecord]: ...

    def validate(self, record: RawProcurementRecord) -> tuple[ValidationIssue, ...]: ...

    def normalize(self, record: RawProcurementRecord) -> NormalizationOutcome: ...
