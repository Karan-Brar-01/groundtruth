"""Versioned, database-ready procurement analysis models."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from groundtruth_analytics.resolution.models import ResolutionResult


@dataclass(frozen=True, slots=True)
class AnalysisConfig:
    feature_version: str = "procurement-features-v1"
    model_version: str = "procurement-baseline-v1"
    minimum_comparable_group_size: int = 3
    minimum_isolation_forest_samples: int = 8
    isolation_forest_estimators: int = 200
    isolation_forest_random_state: int = 1729
    robust_score_scale: float = 3.0
    robust_score_weight: float = 0.5
    isolation_forest_weight: float = 0.5

    def __post_init__(self) -> None:
        if self.minimum_comparable_group_size < 3:
            raise ValueError("Comparable groups require at least three observations")
        if self.minimum_isolation_forest_samples < 8:
            raise ValueError("Isolation Forest requires at least eight observations")
        if self.isolation_forest_estimators < 50:
            raise ValueError("Isolation Forest requires at least 50 trees")
        if self.robust_score_weight + self.isolation_forest_weight != 1:
            raise ValueError("Baseline anomaly weights must sum to 1")


@dataclass(frozen=True, slots=True)
class ProcurementFeature:
    feature_id: str
    project_id: str
    external_source_id: str
    feature_version: str
    contract_value: Decimal | None
    currency: str | None
    tender_duration_days: int | None
    bidder_count: int | None
    single_bid: bool | None
    repeated_supplier_rate: float | None
    supplier_agency_share: float | None
    award_delay_days: int | None
    completion_delay_days: int | None
    amendment_count: int | None
    comparable_value_robust_z: float | None
    agency_supplier_hhi: float | None
    agency_bidder_hhi: float | None
    missing_fields: tuple[str, ...]
    provenance: dict[str, object]


@dataclass(frozen=True, slots=True)
class ProcurementBaselineScore:
    score_id: str
    project_id: str
    external_source_id: str
    feature_version: str
    model_version: str
    robust_score: float | None
    isolation_forest_raw_score: float | None
    isolation_forest_score: float | None
    baseline_outlier_score: float | None
    robust_feature_z: dict[str, float]
    model_features: tuple[str, ...]
    reasons: tuple[str, ...]
    provenance: dict[str, object]


@dataclass(frozen=True, slots=True)
class FeatureDistribution:
    feature: str
    observed_count: int
    missing_count: int
    minimum: float | None
    percentile_25: float | None
    median: float | None
    percentile_75: float | None
    maximum: float | None


@dataclass(frozen=True, slots=True)
class ProcurementAnalysisResult:
    config: AnalysisConfig
    resolution: ResolutionResult
    features: tuple[ProcurementFeature, ...]
    baseline_scores: tuple[ProcurementBaselineScore, ...]
    distributions: tuple[FeatureDistribution, ...]
