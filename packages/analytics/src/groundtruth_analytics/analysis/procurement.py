"""Reproducible procurement features and transparent anomaly baselines."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import replace
from decimal import Decimal
from statistics import median
from typing import cast

import numpy as np
from numpy.typing import NDArray
from sklearn.ensemble import IsolationForest  # type: ignore[import-untyped]

from groundtruth_analytics.analysis.models import (
    AnalysisConfig,
    FeatureDistribution,
    ProcurementAnalysisResult,
    ProcurementBaselineScore,
    ProcurementFeature,
)
from groundtruth_analytics.identifiers import stable_analysis_id, stable_provider_id
from groundtruth_analytics.procurement.models import Money, NormalizedProcurement
from groundtruth_analytics.resolution.models import ResolutionConfig, ResolutionResult
from groundtruth_analytics.resolution.pipeline import resolve_organizations

_MODEL_FEATURES = (
    "comparable_value_robust_z",
    "tender_duration_days",
    "bidder_count",
    "single_bid",
    "repeated_supplier_rate",
    "supplier_agency_share",
    "award_delay_days",
    "completion_delay_days",
    "amendment_count",
    "agency_supplier_hhi",
    "agency_bidder_hhi",
)


def _resolved(external_id: str, resolution: ResolutionResult) -> str:
    return resolution.entity_to_cluster.get(external_id, external_id)


def _issue_codes(record: NormalizedProcurement) -> set[str]:
    return {issue.code for issue in record.issues}


def _consistent_money(values: tuple[Money | None, ...]) -> tuple[Decimal | None, str | None]:
    if not values or any(value is None for value in values):
        return None, None
    present = tuple(value for value in values if value is not None)
    currencies = {value.currency for value in present}
    if len(currencies) != 1 or None in currencies:
        return None, None
    return sum((value.amount for value in present), Decimal("0")), present[0].currency


def _contract_value(record: NormalizedProcurement) -> tuple[Decimal | None, str | None, str]:
    contract_value, currency = _consistent_money(
        tuple(contract.amount for contract in record.contracts)
    )
    if contract_value is not None:
        return contract_value, currency, "contracts"
    award_value, award_currency = _consistent_money(tuple(award.amount for award in record.awards))
    if award_value is not None:
        return award_value, award_currency, "awards_fallback"
    return None, None, "unavailable"


def _hhi(counts: Counter[str]) -> float | None:
    total = sum(counts.values())
    if total == 0:
        return None
    return sum((count / total) ** 2 for count in counts.values())


def _robust_z(values: list[float], target: float, minimum_size: int) -> float | None:
    if len(values) < minimum_size:
        return None
    center = float(median(values))
    deviations = [abs(value - center) for value in values]
    mad = float(median(deviations))
    if mad == 0:
        if target == center:
            return 0.0
        return 8.0 if target > center else -8.0
    return (target - center) / (1.4826 * mad)


def _feature_value(feature: ProcurementFeature, name: str) -> float | None:
    value = getattr(feature, name)
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, int | float):
        return float(value)
    raise TypeError(f"Unsupported numeric feature: {name}")


def _base_features(
    records: tuple[NormalizedProcurement, ...],
    resolution: ResolutionResult,
    config: AnalysisConfig,
) -> tuple[ProcurementFeature, ...]:
    supplier_projects: Counter[str] = Counter()
    agency_suppliers: dict[str, Counter[str]] = defaultdict(Counter)
    agency_bidders: dict[str, Counter[str]] = defaultdict(Counter)
    project_suppliers: dict[str, set[str]] = {}
    project_bidders: dict[str, set[str]] = {}

    for record in records:
        suppliers = {
            _resolved(supplier_id, resolution)
            for award in record.awards
            for supplier_id in award.supplier_ids
        }
        bidders = {
            _resolved(bidder_id, resolution) for bid in record.bids for bidder_id in bid.bidder_ids
        }
        project_suppliers[record.external_source_id] = suppliers
        project_bidders[record.external_source_id] = bidders
        for supplier in suppliers:
            supplier_projects[supplier] += 1
        if record.buyer_id:
            buyer = _resolved(record.buyer_id, resolution)
            agency_suppliers[buyer].update(suppliers)
            agency_bidders[buyer].update(bidders)

    features: list[ProcurementFeature] = []
    for record in records:
        value, currency, value_source = _contract_value(record)
        tender_duration = None
        if record.tender_start_at is not None and record.tender_end_at is not None:
            tender_duration = (record.tender_end_at - record.tender_start_at).days

        missing_bids = "missing.optional.bids" in _issue_codes(record)
        bidders = project_bidders[record.external_source_id]
        bidder_count = None if missing_bids else len(bidders)
        single_bid = bidder_count == 1 if bidder_count is not None else None
        suppliers = project_suppliers[record.external_source_id]
        repeated_supplier_rate = (
            sum(supplier_projects[supplier] > 1 for supplier in suppliers) / len(suppliers)
            if suppliers
            else None
        )

        supplier_share = None
        supplier_hhi = None
        bidder_hhi = None
        if record.buyer_id:
            buyer = _resolved(record.buyer_id, resolution)
            supplier_counts = agency_suppliers[buyer]
            supplier_total = sum(supplier_counts.values())
            if suppliers and supplier_total:
                supplier_share = max(
                    supplier_counts[supplier] / supplier_total for supplier in suppliers
                )
            supplier_hhi = _hhi(supplier_counts)
            bidder_hhi = _hhi(agency_bidders[buyer])

        award_dates = [award.awarded_at for award in record.awards if award.awarded_at]
        award_delay = None
        if record.tender_end_at is not None and award_dates:
            award_delay = (min(award_dates) - record.tender_end_at).days

        completion_delays = [
            (contract.actual_completion_at - contract.planned_completion_at).days
            for contract in record.contracts
            if contract.actual_completion_at is not None
            and contract.planned_completion_at is not None
        ]
        completion_delay = max(completion_delays) if completion_delays else None
        amendment_counts = [
            contract.amendment_count
            for contract in record.contracts
            if contract.amendment_count is not None
        ]
        amendment_count = sum(amendment_counts) if amendment_counts else None

        optional_values = {
            "contract_value": value,
            "currency": currency,
            "tender_duration_days": tender_duration,
            "bidder_count": bidder_count,
            "single_bid": single_bid,
            "repeated_supplier_rate": repeated_supplier_rate,
            "supplier_agency_share": supplier_share,
            "award_delay_days": award_delay,
            "completion_delay_days": completion_delay,
            "amendment_count": amendment_count,
            "agency_supplier_hhi": supplier_hhi,
            "agency_bidder_hhi": bidder_hhi,
        }
        features.append(
            ProcurementFeature(
                feature_id=str(
                    stable_analysis_id(
                        "procurement-feature", config.feature_version, record.external_source_id
                    )
                ),
                project_id=str(stable_provider_id("project", record.external_source_id)),
                external_source_id=record.external_source_id,
                feature_version=config.feature_version,
                contract_value=value,
                currency=currency,
                tender_duration_days=tender_duration,
                bidder_count=bidder_count,
                single_bid=single_bid,
                repeated_supplier_rate=repeated_supplier_rate,
                supplier_agency_share=supplier_share,
                award_delay_days=award_delay,
                completion_delay_days=completion_delay,
                amendment_count=amendment_count,
                comparable_value_robust_z=None,
                agency_supplier_hhi=supplier_hhi,
                agency_bidder_hhi=bidder_hhi,
                missing_fields=tuple(
                    sorted(name for name, item in optional_values.items() if item is None)
                ),
                provenance={
                    "source_record_id": record.external_source_id,
                    "source_payload_hash": record.provenance.payload_hash,
                    "value_source": value_source,
                    "resolution_version": resolution.version,
                },
            )
        )

    comparable: dict[tuple[str, str], list[float]] = defaultdict(list)
    sector_by_id = {record.external_source_id: record.sector for record in records}
    for feature in features:
        if feature.contract_value is not None and feature.currency is not None:
            key = (sector_by_id[feature.external_source_id], feature.currency)
            comparable[key].append(math.log1p(float(feature.contract_value)))
    with_z: list[ProcurementFeature] = []
    for feature in features:
        robust_z = None
        group_name = None
        if feature.contract_value is not None and feature.currency is not None:
            key = (sector_by_id[feature.external_source_id], feature.currency)
            group = comparable[key]
            robust_z = _robust_z(
                group,
                math.log1p(float(feature.contract_value)),
                config.minimum_comparable_group_size,
            )
            group_name = f"sector={key[0]}|currency={key[1]}|n={len(group)}"
        missing = set(feature.missing_fields)
        if robust_z is None:
            missing.add("comparable_value_robust_z")
        provenance = dict(feature.provenance)
        provenance["comparable_group"] = group_name
        with_z.append(
            replace(
                feature,
                comparable_value_robust_z=(round(robust_z, 6) if robust_z is not None else None),
                missing_fields=tuple(sorted(missing)),
                provenance=provenance,
            )
        )
    return tuple(with_z)


def _percentile_rank(values: NDArray[np.float64]) -> NDArray[np.float64]:
    if len(values) <= 1:
        return np.zeros(len(values), dtype=np.float64)
    return np.asarray(
        [
            sum(float(other) < float(value) for other in values) / (len(values) - 1)
            for value in values
        ],
        dtype=np.float64,
    )


def _baseline_scores(
    features: tuple[ProcurementFeature, ...], config: AnalysisConfig
) -> tuple[ProcurementBaselineScore, ...]:
    available_names = tuple(
        name
        for name in _MODEL_FEATURES
        if any(_feature_value(feature, name) is not None for feature in features)
    )
    columns: dict[str, list[float]] = {
        name: [
            value for feature in features if (value := _feature_value(feature, name)) is not None
        ]
        for name in available_names
    }
    robust_by_project: list[dict[str, float]] = []
    robust_scores: list[float | None] = []
    for feature in features:
        feature_z: dict[str, float] = {}
        for name in available_names:
            value = _feature_value(feature, name)
            if value is None:
                continue
            robust_z = _robust_z(columns[name], value, 3)
            if robust_z is not None:
                feature_z[name] = round(robust_z, 6)
        robust_by_project.append(feature_z)
        if feature_z:
            strongest = max(abs(value) for value in feature_z.values())
            robust_scores.append(round(1 - math.exp(-strongest / config.robust_score_scale), 6))
        else:
            robust_scores.append(None)

    isolation_raw: list[float | None] = [None] * len(features)
    isolation_scores: list[float | None] = [None] * len(features)
    if len(features) >= config.minimum_isolation_forest_samples and len(available_names) >= 2:
        matrix_columns: list[list[float]] = []
        for name in available_names:
            values = columns[name]
            fill = float(median(values))
            matrix_columns.append(
                [
                    value if (value := _feature_value(feature, name)) is not None else fill
                    for feature in features
                ]
            )
        matrix = np.asarray(matrix_columns, dtype=np.float64).T
        model = IsolationForest(
            n_estimators=config.isolation_forest_estimators,
            contamination="auto",
            random_state=config.isolation_forest_random_state,
            n_jobs=1,
        )
        model.fit(matrix)
        raw = cast(NDArray[np.float64], -model.score_samples(matrix))
        ranked = _percentile_rank(raw)
        isolation_raw = [round(float(value), 6) for value in raw]
        isolation_scores = [round(float(value), 6) for value in ranked]

    scores: list[ProcurementBaselineScore] = []
    for index, feature in enumerate(features):
        robust_score = robust_scores[index]
        isolation_score = isolation_scores[index]
        components: list[tuple[float, float]] = []
        if robust_score is not None:
            components.append((robust_score, config.robust_score_weight))
        if isolation_score is not None:
            components.append((isolation_score, config.isolation_forest_weight))
        total_weight = sum(weight for _, weight in components)
        combined = (
            sum(value * weight for value, weight in components) / total_weight
            if total_weight
            else None
        )
        strongest_features = sorted(
            robust_by_project[index].items(), key=lambda item: (-abs(item[1]), item[0])
        )
        reasons = [
            f"ROBUST_OUTLIER:{name}" for name, value in strongest_features[:3] if abs(value) >= 2
        ]
        if isolation_score is not None and isolation_score >= 0.9:
            reasons.append("ISOLATION_FOREST_HIGH")
        if not reasons:
            reasons.append("NO_STRONG_BASELINE_SIGNAL")
        scores.append(
            ProcurementBaselineScore(
                score_id=str(
                    stable_analysis_id(
                        "procurement-baseline", config.model_version, feature.external_source_id
                    )
                ),
                project_id=feature.project_id,
                external_source_id=feature.external_source_id,
                feature_version=config.feature_version,
                model_version=config.model_version,
                robust_score=robust_score,
                isolation_forest_raw_score=isolation_raw[index],
                isolation_forest_score=isolation_score,
                baseline_outlier_score=round(combined, 6) if combined is not None else None,
                robust_feature_z=robust_by_project[index],
                model_features=available_names,
                reasons=tuple(reasons),
                provenance={
                    "algorithm": "robust_max_abs_z_plus_isolation_forest",
                    "random_state": config.isolation_forest_random_state,
                    "estimators": config.isolation_forest_estimators,
                    "rgs_component": False,
                },
            )
        )
    return tuple(scores)


def _quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _distributions(features: tuple[ProcurementFeature, ...]) -> tuple[FeatureDistribution, ...]:
    names = ("contract_value", *_MODEL_FEATURES)
    distributions: list[FeatureDistribution] = []
    for name in names:
        values = [
            value for feature in features if (value := _feature_value(feature, name)) is not None
        ]
        distributions.append(
            FeatureDistribution(
                feature=name,
                observed_count=len(values),
                missing_count=len(features) - len(values),
                minimum=round(min(values), 6) if values else None,
                percentile_25=round(_quantile(values, 0.25), 6) if values else None,
                median=round(_quantile(values, 0.5), 6) if values else None,
                percentile_75=round(_quantile(values, 0.75), 6) if values else None,
                maximum=round(max(values), 6) if values else None,
            )
        )
    return tuple(distributions)


def analyze_procurement(
    records: tuple[NormalizedProcurement, ...],
    analysis_config: AnalysisConfig | None = None,
    resolution_config: ResolutionConfig | None = None,
) -> ProcurementAnalysisResult:
    """Resolve organizations, compute supported features, and fit procurement baselines."""

    selected = analysis_config or AnalysisConfig()
    resolution = resolve_organizations(records, resolution_config)
    features = _base_features(records, resolution, selected)
    return ProcurementAnalysisResult(
        config=selected,
        resolution=resolution,
        features=features,
        baseline_scores=_baseline_scores(features, selected),
        distributions=_distributions(features),
    )
