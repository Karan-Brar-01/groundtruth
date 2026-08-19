"""Versioned models for temporal mining, evidence fusion, and evaluation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

EvidenceComponent = Literal["procurement", "network", "temporal", "physical", "spatial"]
ExplanationComponent = Literal[
    "procurement", "network", "temporal", "physical", "spatial", "multi_view"
]


@dataclass(frozen=True, slots=True)
class PhysicalSeriesObservation:
    period_start: date
    period_end: date
    features: Mapping[str, float]
    quality_score: float
    provenance: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProjectPhysicalSeries:
    project_id: str
    project_external_source_id: str
    administrative_start: date | None
    administrative_end: date | None
    observations: tuple[PhysicalSeriesObservation, ...]
    provenance: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TemporalMiningConfig:
    normalization_version: str = "satellite-robust-normalization-v1"
    feature_version: str = "temporal-physical-signatures-v1"
    clustering_version: str = "physical-signature-kmeans-v1"
    interpretation_version: str = "cluster-interpretation-v1"
    feature_names: tuple[str, ...] = (
        "ndvi_mean",
        "ndwi_mean",
        "ndbi_mean",
        "brightness_mean",
    )
    change_mad_multiplier: float = 1.0
    minimum_change_magnitude: float = 0.15
    active_fraction_of_peak: float = 0.35
    stabilization_periods: int = 2
    cluster_count: int = 3
    cluster_random_state: int = 1729
    cluster_n_init: int = 20

    def __post_init__(self) -> None:
        if len(self.feature_names) < 2:
            raise ValueError("Temporal mining requires at least two satellite features")
        if self.change_mad_multiplier <= 0 or self.minimum_change_magnitude < 0:
            raise ValueError("Change thresholds must be non-negative")
        if not 0 < self.active_fraction_of_peak <= 1:
            raise ValueError("active_fraction_of_peak must be within (0, 1]")
        if self.stabilization_periods < 1 or self.cluster_count < 2:
            raise ValueError("Temporal stabilization and clustering limits are invalid")


@dataclass(frozen=True, slots=True)
class NormalizedObservation:
    period_start: date
    period_end: date
    normalized_features: Mapping[str, float]
    quality_score: float


@dataclass(frozen=True, slots=True)
class ChangePoint:
    event_date: date
    magnitude: float
    threshold: float
    meaningful: bool
    feature_deltas: Mapping[str, float]
    quality_score: float


@dataclass(frozen=True, slots=True)
class PhysicalDevelopmentSignature:
    feature_id: str
    project_id: str
    project_external_source_id: str
    feature_version: str
    normalization_version: str
    normalized_observations: tuple[NormalizedObservation, ...]
    change_points: tuple[ChangePoint, ...]
    first_meaningful_change_at: date | None
    major_change_point_at: date | None
    peak_activity_at: date | None
    stabilization_at: date | None
    activity_start_offset_days: int | None
    activity_magnitude: float
    activity_duration_days: int
    change_point_count: int
    change_during_execution: float | None
    pre_start_change: float | None
    post_completion_change: float | None
    signature_vector: Mapping[str, float]
    cluster_id: str | None
    cluster_distance: float | None
    provenance: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ClusterInterpretation:
    interpretation_id: str
    cluster_id: str
    clustering_version: str
    interpretation_version: str
    member_project_ids: tuple[str, ...]
    summary: str
    comparative_evidence: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class TemporalMiningResult:
    config: TemporalMiningConfig
    signatures: tuple[PhysicalDevelopmentSignature, ...]
    interpretations: tuple[ClusterInterpretation, ...]
    cohort_normalization: Mapping[str, Mapping[str, float]]


@dataclass(frozen=True, slots=True)
class ComponentInput:
    project_id: str
    project_external_source_id: str
    component: EvidenceComponent
    raw_score: float | None
    normalized_score: float | None
    evidence: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ScoringConfig:
    scoring_version: str = "rgs-transparent-ensemble-v1"
    explanation_version: str = "rgs-explanations-v1"
    component_weights: Mapping[EvidenceComponent, float] = field(
        default_factory=lambda: {
            "procurement": 0.25,
            "network": 0.15,
            "temporal": 0.25,
            "physical": 0.25,
            "spatial": 0.10,
        }
    )
    minimum_available_components: int = 3
    explanation_score_threshold: float = 60.0
    high_component_threshold: float = 70.0

    def __post_init__(self) -> None:
        expected = {"procurement", "network", "temporal", "physical", "spatial"}
        if set(self.component_weights) != expected:
            raise ValueError("Scoring weights must define exactly the five evidence views")
        if any(weight <= 0 or weight > 1 for weight in self.component_weights.values()):
            raise ValueError("Scoring weights must be within (0, 1]")
        if abs(sum(self.component_weights.values()) - 1.0) > 1e-9:
            raise ValueError("Scoring weights must sum to 1")
        if not 1 <= self.minimum_available_components <= 5:
            raise ValueError("minimum_available_components must be between 1 and 5")


@dataclass(frozen=True, slots=True)
class ComponentScore:
    score_id: str
    project_id: str
    project_external_source_id: str
    component: EvidenceComponent
    raw_score: float | None
    normalized_score: float
    nominal_weight: float
    effective_weight: float
    contribution: float
    model_version: str
    evidence: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Explanation:
    explanation_id: str
    rgs_id: str
    component: ExplanationComponent
    code: str
    severity: float
    message: str
    evidence: Mapping[str, object]
    sort_order: int


@dataclass(frozen=True, slots=True)
class RealityGapScore:
    rgs_id: str
    project_id: str
    project_external_source_id: str
    score: float | None
    scoring_version: str
    available_components: int
    component_scores: tuple[ComponentScore, ...]
    explanations: tuple[Explanation, ...]
    methodology: Mapping[str, object]
    provenance: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ScoringResult:
    config: ScoringConfig
    scores: tuple[RealityGapScore, ...]
