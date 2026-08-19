"""Provider-neutral procurement normalization orchestration."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime

from groundtruth_analytics.procurement.input import LoadedInput
from groundtruth_analytics.procurement.models import DataQualityReport, IngestionResult
from groundtruth_analytics.procurement.provider import ProcurementProvider


def run_ingestion(provider: ProcurementProvider, source: LoadedInput) -> IngestionResult:
    """Extract, normalize, and summarize a dataset without performing writes."""

    outcomes = tuple(provider.normalize(raw_record) for raw_record in provider.extract(source))
    issue_counts: Counter[str] = Counter()
    missing_optional: Counter[str] = Counter()
    external_ids: Counter[str] = Counter()
    errors = 0
    warnings = 0
    accepted = 0
    for outcome in outcomes:
        external_ids[outcome.raw.external_source_id] += 1
        if outcome.accepted:
            accepted += 1
        for issue in outcome.issues:
            issue_counts[issue.code] += 1
            if issue.code.startswith("missing.optional."):
                missing_optional[issue.code.removeprefix("missing.optional.")] += 1
            if issue.severity == "error":
                errors += 1
            elif issue.severity == "warning":
                warnings += 1

    duplicate_count = sum(count - 1 for count in external_ids.values() if count > 1)
    quality = DataQualityReport(
        provider_key=provider.provider_key,
        source_url=source.source_url,
        generated_at=datetime.now(UTC),
        input_records=len(outcomes),
        accepted_records=accepted,
        rejected_records=len(outcomes) - accepted,
        duplicate_external_ids=duplicate_count,
        error_count=errors,
        warning_count=warnings,
        issue_counts=dict(sorted(issue_counts.items())),
        missing_optional_fields=dict(sorted(missing_optional.items())),
    )
    return IngestionResult(outcomes=outcomes, quality=quality)
