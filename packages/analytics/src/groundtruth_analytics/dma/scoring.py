"""Transparent configurable Reality Gap Score ensemble and explanations."""

from __future__ import annotations

from collections import defaultdict

from groundtruth_analytics.dma.models import (
    ComponentInput,
    ComponentScore,
    EvidenceComponent,
    Explanation,
    ExplanationComponent,
    RealityGapScore,
    ScoringConfig,
    ScoringResult,
)
from groundtruth_analytics.identifiers import stable_analysis_id

_COMPONENT_ORDER: tuple[EvidenceComponent, ...] = (
    "procurement",
    "network",
    "temporal",
    "physical",
    "spatial",
)

_GENERIC_MESSAGES: dict[EvidenceComponent, tuple[str, str]] = {
    "procurement": (
        "PROCUREMENT_EVIDENCE_ELEVATED",
        "Procurement features are unusual relative to the analyzed comparison group.",
    ),
    "network": (
        "NETWORK_EVIDENCE_ELEVATED",
        "Relationship-network features are unusual relative to the analyzed network.",
    ),
    "temporal": (
        "TEMPORAL_EVIDENCE_ELEVATED",
        "The timing of detected physical change differs from the administrative timeline.",
    ),
    "physical": (
        "PHYSICAL_EVIDENCE_ELEVATED",
        "The detected physical-development signature is unusual within the analyzed cohort.",
    ),
    "spatial": (
        "SPATIAL_EVIDENCE_ELEVATED",
        "The project has a spatial relationship that warrants contextual review.",
    ),
}


def _number(value: object, default: float = 0.0) -> float:
    return float(value) if isinstance(value, int | float) else default


def _string_set(value: object) -> set[str]:
    if not isinstance(value, list | tuple | set | frozenset):
        return set()
    return {str(item) for item in value}


def _specific_explanation(
    component: ComponentScore,
) -> tuple[str, str] | None:
    evidence = component.evidence
    if component.component == "procurement" and evidence.get("baseline_reasons"):
        return (
            "PROCUREMENT_BASELINE_OUTLIER",
            (
                "Procurement baseline indicators place this project toward the unusual end "
                "of its cohort."
            ),
        )
    if component.component == "network":
        if evidence.get("repeated_cobid_count", 0):
            return (
                "NETWORK_REPEATED_COBID_EVIDENCE",
                (
                    "Resolved bidders recur together across multiple observed tenders; "
                    "contextual review is appropriate."
                ),
            )
        if _number(evidence.get("maximum_agency_concentration")) >= 0.75:
            return (
                "NETWORK_AGENCY_CONCENTRATION_HIGH",
                "Observed supplier–agency relationships are comparatively concentrated.",
            )
    if component.component == "temporal":
        if _number(evidence.get("pre_start_change")) >= 0.35:
            return (
                "TEMPORAL_PRE_START_CHANGE",
                (
                    "A substantial share of detected change occurs before the recorded "
                    "execution start."
                ),
            )
        if _number(evidence.get("activity_start_offset_days")) >= 90:
            return (
                "TEMPORAL_ACTIVITY_DELAYED",
                "First meaningful detected change occurs well after the recorded execution start.",
            )
    if component.component == "physical":
        if evidence.get("low_detectable_activity") is True:
            return (
                "PHYSICAL_LOW_DETECTABLE_ACTIVITY",
                "Little physical change is detectable during the available observation window.",
            )
        if evidence.get("short_intense_activity") is True:
            return (
                "PHYSICAL_SHORT_INTENSE_ACTIVITY",
                "Detected physical change is concentrated in a comparatively short interval.",
            )
    if component.component == "spatial":
        relation_types = _string_set(evidence.get("relation_types"))
        if "near_duplicate_footprint" in relation_types:
            return (
                "SPATIAL_NEAR_DUPLICATE_FOOTPRINT",
                "The reviewed footprint substantially overlaps another project footprint.",
            )
        if "repeated_corridor" in relation_types:
            return (
                "SPATIAL_REPEATED_CORRIDOR",
                "The reviewed alignment shares a substantial corridor with another project.",
            )
    return None


def _explanations(
    rgs_id: str,
    components: tuple[ComponentScore, ...],
    config: ScoringConfig,
) -> tuple[Explanation, ...]:
    candidates: list[tuple[ExplanationComponent, str, float, str, dict[str, object]]] = []
    high_components = [
        item for item in components if item.normalized_score >= config.high_component_threshold
    ]
    for component in components:
        if (
            component.effective_weight == 0
            or component.normalized_score < config.explanation_score_threshold
        ):
            continue
        code, message = _specific_explanation(component) or _GENERIC_MESSAGES[component.component]
        candidates.append(
            (
                component.component,
                code,
                component.normalized_score / 100,
                message,
                {
                    "component_score": component.normalized_score,
                    "component_contribution": component.contribution,
                    "model_version": component.model_version,
                    "source_evidence": component.evidence,
                },
            )
        )
    if len(high_components) >= 2:
        candidates.append(
            (
                "multi_view",
                "MULTI_VIEW_EVIDENCE_ELEVATED",
                min(item.normalized_score for item in high_components) / 100,
                "Multiple independent evidence views are elevated, increasing review priority.",
                {
                    "components": tuple(item.component for item in high_components),
                    "scores": {
                        item.component: item.normalized_score for item in high_components
                    },
                    "not_fraud_probability": True,
                },
            )
        )
    ordered = sorted(candidates, key=lambda item: (-item[2], item[0], item[1]))
    return tuple(
        Explanation(
            explanation_id=str(
                stable_analysis_id(
                    "rgs-explanation", config.explanation_version, f"{rgs_id}:{code}"
                )
            ),
            rgs_id=rgs_id,
            component=component,
            code=code,
            severity=severity,
            message=message,
            evidence=evidence,
            sort_order=index,
        )
        for index, (component, code, severity, message, evidence) in enumerate(ordered, start=1)
    )


def calculate_rgs(
    inputs: tuple[ComponentInput, ...], config: ScoringConfig | None = None
) -> ScoringResult:
    """Fuse observed views with explicit missing-data weight renormalization."""

    selected = config or ScoringConfig()
    by_project: dict[str, list[ComponentInput]] = defaultdict(list)
    for item in inputs:
        by_project[item.project_id].append(item)

    results: list[RealityGapScore] = []
    for project_id, project_inputs in sorted(by_project.items()):
        components = {item.component: item for item in project_inputs}
        if len(components) != len(project_inputs):
            raise ValueError(f"Duplicate component input for project {project_id}")
        external_ids = {item.project_external_source_id for item in project_inputs}
        if len(external_ids) != 1:
            raise ValueError(f"Inconsistent external project IDs for {project_id}")
        external_id = next(iter(external_ids))
        for item in project_inputs:
            if item.normalized_score is not None and not 0 <= item.normalized_score <= 1:
                raise ValueError("Normalized component inputs must be within [0, 1]")

        available_weight = sum(
            selected.component_weights[name]
            for name, item in components.items()
            if item.normalized_score is not None
        )
        available_count = sum(
            item.normalized_score is not None for item in components.values()
        )
        component_scores: list[ComponentScore] = []
        for name in _COMPONENT_ORDER:
            current_input = components.get(name)
            normalized = (
                current_input.normalized_score
                if current_input and current_input.normalized_score is not None
                else None
            )
            nominal_weight = selected.component_weights[name]
            effective_weight = (
                nominal_weight / available_weight
                if normalized is not None and available_weight > 0
                else 0.0
            )
            normalized_100 = (normalized or 0.0) * 100
            component_scores.append(
                ComponentScore(
                    score_id=str(
                        stable_analysis_id(
                            "anomaly-component-score",
                            selected.scoring_version,
                            f"{project_id}:{name}",
                        )
                    ),
                    project_id=project_id,
                    project_external_source_id=external_id,
                    component=name,
                    raw_score=current_input.raw_score if current_input else None,
                    normalized_score=normalized_100,
                    nominal_weight=nominal_weight,
                    effective_weight=effective_weight,
                    contribution=normalized_100 * effective_weight,
                    model_version=selected.scoring_version,
                    evidence={
                        **(current_input.evidence if current_input else {}),
                        "missing": normalized is None,
                        "nominal_weight": nominal_weight,
                        "effective_weight": effective_weight,
                        "missing_data_policy": "renormalize_observed_views",
                    },
                )
            )
        score = (
            sum(item.contribution for item in component_scores)
            if available_count >= selected.minimum_available_components
            else None
        )
        rgs_id = str(
            stable_analysis_id("reality-gap-score", selected.scoring_version, project_id)
        )
        component_tuple = tuple(component_scores)
        results.append(
            RealityGapScore(
                rgs_id=rgs_id,
                project_id=project_id,
                project_external_source_id=external_id,
                score=score,
                scoring_version=selected.scoring_version,
                available_components=available_count,
                component_scores=component_tuple,
                explanations=_explanations(rgs_id, component_tuple, selected),
                methodology={
                    "ensemble": "weighted_arithmetic_mean",
                    "component_weights": dict(selected.component_weights),
                    "missing_data_policy": "renormalize_observed_views",
                    "minimum_available_components": selected.minimum_available_components,
                    "score_range": [0, 100],
                    "not_fraud_probability": True,
                },
                provenance={
                    "scoring_version": selected.scoring_version,
                    "explanation_version": selected.explanation_version,
                    "deterministic": True,
                    "purpose": "high-priority review ranking",
                },
            )
        )
    return ScoringResult(selected, tuple(results))
