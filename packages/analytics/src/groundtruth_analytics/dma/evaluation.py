"""Executable deterministic evaluation for the primary DMA intelligence layer."""

from __future__ import annotations

import csv
import io
import json
import math
import os
import warnings
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from groundtruth_analytics.analysis.demo import demo_analysis_records
from groundtruth_analytics.analysis.procurement import analyze_procurement
from groundtruth_analytics.dma.components import build_component_inputs
from groundtruth_analytics.dma.demo import (
    demo_physical_series,
    inject_pre_start_physical_change,
)
from groundtruth_analytics.dma.models import (
    ComponentInput,
    RealityGapScore,
    ScoringResult,
    TemporalMiningResult,
)
from groundtruth_analytics.dma.scoring import calculate_rgs
from groundtruth_analytics.dma.temporal import analyze_physical_development
from groundtruth_analytics.network.mining import analyze_network
from groundtruth_analytics.spatial.mining import analyze_spatial_relations
from groundtruth_analytics.spatial.provider import DemoLocationProvider
from groundtruth_analytics.spatial.resolution import resolve_locations


@dataclass(frozen=True, slots=True)
class DemoIntelligenceRun:
    temporal: TemporalMiningResult
    scoring: ScoringResult
    component_inputs: tuple[ComponentInput, ...]


def _spatial_bridge() -> dict[str, str]:
    return {f"demo-py-{index:03d}": f"analysis-demo-{index:03d}" for index in range(1, 8)}


def run_demo_intelligence(
    *, injected_target: str | None = None
) -> DemoIntelligenceRun:
    records = demo_analysis_records()
    previous_cpu_limit = os.environ.get("LOKY_MAX_CPU_COUNT")
    os.environ["LOKY_MAX_CPU_COUNT"] = previous_cpu_limit or "1"
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message="Could not find the number of physical cores.*",
                category=UserWarning,
            )
            procurement = analyze_procurement(records)
            network = analyze_network(records, resolution=procurement.resolution)
            spatial = analyze_spatial_relations(
                resolve_locations(DemoLocationProvider().observations())
            )
            series = demo_physical_series(records)
            if injected_target is not None:
                series = inject_pre_start_physical_change(series, injected_target)
            temporal = analyze_physical_development(series)
    finally:
        if previous_cpu_limit is None:
            del os.environ["LOKY_MAX_CPU_COUNT"]
        else:
            os.environ["LOKY_MAX_CPU_COUNT"] = previous_cpu_limit
    inputs = build_component_inputs(
        procurement,
        network,
        temporal,
        spatial,
        spatial_external_id_bridge=_spatial_bridge(),
    )
    return DemoIntelligenceRun(temporal, calculate_rgs(inputs), inputs)


def _quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _ranked(result: ScoringResult) -> list[RealityGapScore]:
    return sorted(
        (item for item in result.scores if item.score is not None),
        key=lambda item: (-float(item.score or 0), item.project_external_source_id),
    )


def evaluate_demo_intelligence(top_k: int = 5) -> tuple[DemoIntelligenceRun, dict[str, object]]:
    """Evaluate score behavior, view ablations, and known synthetic anomaly recovery."""

    if top_k < 1:
        raise ValueError("top_k must be positive")
    baseline = run_demo_intelligence()
    ranked = _ranked(baseline.scoring)
    scores = [float(item.score or 0) for item in ranked]
    top_rows = [
        {
            "rank": index,
            "project_external_source_id": item.project_external_source_id,
            "rgs": item.score,
            "available_components": item.available_components,
            "component_scores": {
                component.component: component.normalized_score
                for component in item.component_scores
            },
            "explanation_codes": [explanation.code for explanation in item.explanations],
        }
        for index, item in enumerate(ranked[:top_k], start=1)
    ]

    ablations: dict[str, object] = {}
    baseline_by_project = {item.project_id: float(item.score or 0) for item in ranked}
    baseline_top = {item.project_id for item in ranked[:top_k]}
    for component in (
        "procurement",
        "network",
        "temporal",
        "physical",
        "spatial",
    ):
        ablated_inputs = tuple(
            replace(
                item,
                normalized_score=None,
                evidence={**item.evidence, "evaluation_ablation": component},
            )
            if item.component == component
            else item
            for item in baseline.component_inputs
        )
        result = calculate_rgs(ablated_inputs, baseline.scoring.config)
        ablated_ranked = _ranked(result)
        ablated_by_project = {
            item.project_id: float(item.score or 0) for item in ablated_ranked
        }
        ablations[component] = {
            "mean_absolute_score_delta": sum(
                abs(baseline_by_project[project_id] - ablated_by_project[project_id])
                for project_id in baseline_by_project
            )
            / len(baseline_by_project),
            "top_k_overlap": len(
                baseline_top.intersection(item.project_id for item in ablated_ranked[:top_k])
            )
            / min(top_k, len(baseline_top)),
            "top_project_after_ablation": (
                ablated_ranked[0].project_external_source_id if ablated_ranked else None
            ),
        }

    injection_target = "analysis-demo-002"
    injected = run_demo_intelligence(injected_target=injection_target)
    injected_ranked = _ranked(injected.scoring)
    baseline_ranks = {
        item.project_external_source_id: index
        for index, item in enumerate(ranked, start=1)
    }
    injected_ranks = {
        item.project_external_source_id: index
        for index, item in enumerate(injected_ranked, start=1)
    }
    injection = {
        "target_project_external_source_id": injection_target,
        "injection": "pre_start_spectral_shift",
        "baseline_rank": baseline_ranks[injection_target],
        "injected_rank": injected_ranks[injection_target],
        "rank_improvement": baseline_ranks[injection_target] - injected_ranks[injection_target],
        "recovered_in_top_k": injected_ranks[injection_target] <= top_k,
        "ground_truth_scope": "synthetic evaluation injection only",
    }
    report: dict[str, object] = {
        "evaluation_version": "dma-evaluation-v1",
        "scoring_version": baseline.scoring.config.scoring_version,
        "synthetic": True,
        "not_fraud_probability": True,
        "project_count": len(ranked),
        "score_distribution": {
            "minimum": min(scores),
            "percentile_25": _quantile(scores, 0.25),
            "median": _quantile(scores, 0.5),
            "percentile_75": _quantile(scores, 0.75),
            "maximum": max(scores),
        },
        "top_k": top_rows,
        "ablation": ablations,
        "synthetic_anomaly_injection_recovery": injection,
    }
    return baseline, report


def write_evaluation_artifacts(
    report: dict[str, object], output_dir: Path, computed_at: datetime
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "evaluation_report.json"
    payload = {**report, "computed_at": computed_at}
    temporary = json_path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    temporary.replace(json_path)

    top_rows = report.get("top_k")
    if not isinstance(top_rows, list):
        raise ValueError("Evaluation report top_k must be a list")
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=(
            "rank",
            "project_external_source_id",
            "rgs",
            "available_components",
            "component_scores",
            "explanation_codes",
        ),
    )
    writer.writeheader()
    for value in top_rows:
        if not isinstance(value, dict):
            raise ValueError("Evaluation top-K row must be an object")
        writer.writerow(
            {
                **value,
                "component_scores": json.dumps(value["component_scores"], sort_keys=True),
                "explanation_codes": json.dumps(value["explanation_codes"]),
            }
        )
    csv_path = output_dir / "top_k_review.csv"
    csv_path.write_text(buffer.getvalue(), encoding="utf-8")
    return json_path, csv_path
