"""Transparent construction of the five independent RGS component inputs."""

from __future__ import annotations

import math
from collections import defaultdict
from statistics import median
from typing import cast

from groundtruth_analytics.analysis.models import ProcurementAnalysisResult
from groundtruth_analytics.dma.models import (
    ComponentInput,
    EvidenceComponent,
    TemporalMiningResult,
)
from groundtruth_analytics.network.models import NetworkAnalysisResult
from groundtruth_analytics.spatial.models import SpatialAnalysisResult


def _percentile(values: dict[str, float]) -> dict[str, float]:
    if len(values) <= 1:
        return {key: 0.0 for key in values}
    return {
        key: sum(other < value for other in values.values()) / (len(values) - 1)
        for key, value in values.items()
    }


def _robust_outlier(values: dict[str, float]) -> dict[str, float]:
    observed = list(values.values())
    center = float(median(observed))
    mad = float(median(abs(value - center) for value in observed))
    if mad <= 1e-12:
        return {key: (0.0 if value == center else 1.0) for key, value in values.items()}
    return {
        key: 1 - math.exp(-abs(value - center) / (3 * 1.4826 * mad))
        for key, value in values.items()
    }


def _procurement_inputs(
    result: ProcurementAnalysisResult,
) -> dict[str, ComponentInput]:
    return {
        item.external_source_id: ComponentInput(
            project_id=item.project_id,
            project_external_source_id=item.external_source_id,
            component="procurement",
            raw_score=item.isolation_forest_raw_score,
            normalized_score=item.baseline_outlier_score,
            evidence={
                "feature_version": item.feature_version,
                "baseline_model_version": item.model_version,
                "robust_score": item.robust_score,
                "isolation_forest_score": item.isolation_forest_score,
                "baseline_reasons": item.reasons,
                "robust_feature_z": item.robust_feature_z,
            },
        )
        for item in result.baseline_scores
    }


def _network_inputs(
    result: NetworkAnalysisResult, project_ids: dict[str, str]
) -> dict[str, ComponentInput]:
    organization_features = {
        item.organization_id: item
        for item in result.graph_features
        if item.organization_id is not None
    }
    evidence_by_project: dict[str, dict[str, float]] = defaultdict(
        lambda: {
            "maximum_weighted_degree": 0.0,
            "maximum_pagerank": 0.0,
            "repeated_cobid_count": 0.0,
            "maximum_agency_concentration": 0.0,
        }
    )
    for edge in result.organization_project_edges:
        feature = organization_features.get(edge.organization_id)
        if feature is None:
            continue
        evidence = evidence_by_project[edge.project_external_source_id]
        evidence["maximum_weighted_degree"] = max(
            evidence["maximum_weighted_degree"], feature.weighted_degree
        )
        evidence["maximum_pagerank"] = max(evidence["maximum_pagerank"], feature.pagerank)
        evidence["repeated_cobid_count"] = max(
            evidence["repeated_cobid_count"], float(feature.repeated_cobid_count or 0)
        )
        concentrations = (
            feature.agency_concentration,
            feature.supplier_concentration,
        )
        evidence["maximum_agency_concentration"] = max(
            [
                evidence["maximum_agency_concentration"],
                *(value for value in concentrations if value is not None),
            ]
        )

    weighted = {
        external_id: evidence["maximum_weighted_degree"]
        for external_id, evidence in evidence_by_project.items()
    }
    pagerank = {
        external_id: evidence["maximum_pagerank"]
        for external_id, evidence in evidence_by_project.items()
    }
    weighted_rank = _percentile(weighted)
    pagerank_rank = _percentile(pagerank)
    inputs: dict[str, ComponentInput] = {}
    for external_id, project_id in project_ids.items():
        current_evidence = evidence_by_project.get(external_id)
        if current_evidence is None:
            inputs[external_id] = ComponentInput(
                project_id,
                external_id,
                "network",
                None,
                None,
                {"missing_reason": "NO_NETWORK_EVIDENCE"},
            )
            continue
        repeat_signal = min(1.0, current_evidence["repeated_cobid_count"] / 2)
        concentration_signal = current_evidence["maximum_agency_concentration"]
        normalized = max(
            repeat_signal,
            concentration_signal * 0.75,
            weighted_rank[external_id] * 0.65,
            pagerank_rank[external_id] * 0.65,
        )
        inputs[external_id] = ComponentInput(
            project_id=project_id,
            project_external_source_id=external_id,
            component="network",
            raw_score=max(current_evidence.values()),
            normalized_score=normalized,
            evidence={
                **current_evidence,
                "weighted_degree_percentile": weighted_rank[external_id],
                "pagerank_percentile": pagerank_rank[external_id],
                "feature_version": result.config.feature_version,
                "formula": "max(repeat, concentration*0.75, degree_pct*0.65, pagerank_pct*0.65)",
                "not_collusion_inference": True,
            },
        )
    return inputs


def _temporal_physical_inputs(
    result: TemporalMiningResult,
) -> tuple[dict[str, ComponentInput], dict[str, ComponentInput]]:
    magnitudes = {
        item.project_external_source_id: item.activity_magnitude for item in result.signatures
    }
    durations = {
        item.project_external_source_id: float(item.activity_duration_days)
        for item in result.signatures
    }
    peaks = {
        item.project_external_source_id: item.signature_vector["peak_activity"]
        for item in result.signatures
    }
    distances = {
        item.project_external_source_id: item.cluster_distance or 0.0
        for item in result.signatures
    }
    magnitude_outlier = _robust_outlier(magnitudes)
    duration_outlier = _robust_outlier(durations)
    peak_outlier = _robust_outlier(peaks)
    distance_rank = _percentile(distances)
    magnitude_center = float(median(magnitudes.values()))

    temporal: dict[str, ComponentInput] = {}
    physical: dict[str, ComponentInput] = {}
    for item in result.signatures:
        external_id = item.project_external_source_id
        pre_start = item.pre_start_change or 0.0
        during = item.change_during_execution or 0.0
        offset = item.activity_start_offset_days
        offset_signal = min(1.0, abs(offset or 0) / 180.0)
        temporal_score = max(pre_start, offset_signal * 0.85, (1 - during) * 0.75)
        temporal[external_id] = ComponentInput(
            project_id=item.project_id,
            project_external_source_id=external_id,
            component="temporal",
            raw_score=float(offset) if offset is not None else None,
            normalized_score=temporal_score,
            evidence={
                "feature_version": item.feature_version,
                "first_meaningful_change_at": item.first_meaningful_change_at,
                "activity_start_offset_days": offset,
                "pre_start_change": pre_start,
                "change_during_execution": during,
                "post_completion_change": item.post_completion_change,
                "cluster_id": item.cluster_id,
                "cluster_distance": item.cluster_distance,
                "formula": "max(pre_start, abs(offset)/180*0.85, lack_during*0.75)",
            },
        )

        low_activity = item.activity_magnitude < magnitude_center * 0.25
        short_intense = (
            item.activity_duration_days <= 35
            and item.signature_vector["peak_activity"] > median(peaks.values())
        )
        physical_score = max(
            magnitude_outlier[external_id],
            duration_outlier[external_id] * 0.75,
            peak_outlier[external_id] * 0.75,
            distance_rank[external_id] * 0.70,
            0.9 if low_activity else 0.0,
        )
        physical[external_id] = ComponentInput(
            project_id=item.project_id,
            project_external_source_id=external_id,
            component="physical",
            raw_score=item.activity_magnitude,
            normalized_score=physical_score,
            evidence={
                "feature_version": item.feature_version,
                "normalization_version": item.normalization_version,
                "activity_magnitude": item.activity_magnitude,
                "activity_duration_days": item.activity_duration_days,
                "change_point_count": item.change_point_count,
                "peak_activity": item.signature_vector["peak_activity"],
                "magnitude_outlier_score": magnitude_outlier[external_id],
                "duration_outlier_score": duration_outlier[external_id],
                "peak_outlier_score": peak_outlier[external_id],
                "cluster_distance_percentile": distance_rank[external_id],
                "low_detectable_activity": low_activity,
                "short_intense_activity": short_intense,
                "formula": "max(robust magnitude, duration, peak, cluster distance, low activity)",
            },
        )
    return temporal, physical


def _spatial_inputs(
    result: SpatialAnalysisResult,
    project_ids: dict[str, str],
    external_id_bridge: dict[str, str] | None,
) -> dict[str, ComponentInput]:
    bridge = external_id_bridge or {}
    evidence_by_project: dict[str, dict[str, object]] = {}
    for relation in result.relations:
        for source_external_id in (
            relation.project_a_external_source_id,
            relation.project_b_external_source_id,
        ):
            external_id = bridge.get(source_external_id, source_external_id)
            current = evidence_by_project.setdefault(
                external_id,
                {"relation_types": set(), "maximum_overlap_ratio": 0.0},
            )
            relation_types = current["relation_types"]
            if isinstance(relation_types, set):
                relation_types.update(relation.relation_types)
            overlap_value = current["maximum_overlap_ratio"]
            overlap = float(overlap_value) if isinstance(overlap_value, int | float) else 0.0
            current["maximum_overlap_ratio"] = max(overlap, relation.overlap_ratio)

    inputs: dict[str, ComponentInput] = {}
    type_scores = {
        "nearby_project": 0.10,
        "repeated_corridor": 0.70,
        "high_overlap": 0.80,
        "near_duplicate_footprint": 0.95,
    }
    for external_id, project_id in project_ids.items():
        evidence = evidence_by_project.get(external_id)
        if evidence is None:
            inputs[external_id] = ComponentInput(
                project_id,
                external_id,
                "spatial",
                None,
                None,
                {"missing_reason": "NO_ELIGIBLE_SPATIAL_RELATION"},
            )
            continue
        relation_types = tuple(sorted(cast(set[str], evidence["relation_types"])))
        normalized = max(type_scores[name] for name in relation_types)
        inputs[external_id] = ComponentInput(
            project_id=project_id,
            project_external_source_id=external_id,
            component="spatial",
            raw_score=(
                float(evidence["maximum_overlap_ratio"])
                if isinstance(evidence["maximum_overlap_ratio"], int | float)
                else 0.0
            ),
            normalized_score=normalized,
            evidence={
                "feature_version": result.config.feature_version,
                "relation_types": relation_types,
                "maximum_overlap_ratio": evidence["maximum_overlap_ratio"],
                "ordinary_proximity_requires_context": True,
            },
        )
    return inputs


def build_component_inputs(
    procurement: ProcurementAnalysisResult,
    network: NetworkAnalysisResult,
    temporal: TemporalMiningResult,
    spatial: SpatialAnalysisResult,
    *,
    spatial_external_id_bridge: dict[str, str] | None = None,
) -> tuple[ComponentInput, ...]:
    """Create all five separately inspectable evidence-view inputs."""

    project_ids = {
        item.external_source_id: item.project_id for item in procurement.features
    }
    procurement_inputs = _procurement_inputs(procurement)
    network_inputs = _network_inputs(network, project_ids)
    temporal_inputs, physical_inputs = _temporal_physical_inputs(temporal)
    spatial_inputs = _spatial_inputs(spatial, project_ids, spatial_external_id_bridge)
    views: dict[EvidenceComponent, dict[str, ComponentInput]] = {
        "procurement": procurement_inputs,
        "network": network_inputs,
        "temporal": temporal_inputs,
        "physical": physical_inputs,
        "spatial": spatial_inputs,
    }
    component_order: tuple[EvidenceComponent, ...] = (
        "procurement",
        "network",
        "temporal",
        "physical",
        "spatial",
    )
    return tuple(
        views[component][external_id]
        for external_id in sorted(project_ids)
        for component in component_order
    )
