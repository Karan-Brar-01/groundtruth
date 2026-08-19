from __future__ import annotations

from groundtruth_analytics.analysis.demo import demo_analysis_records
from groundtruth_analytics.normalization import (
    legal_name_key,
    normalize_identifier,
    normalize_string,
)
from groundtruth_analytics.resolution.models import ResolutionConfig, ResolutionEntity
from groundtruth_analytics.resolution.pipeline import resolve_organizations, score_pair


def _entity(
    external_id: str,
    name: str,
    *,
    identifier: str | None = None,
    country: str = "PY",
) -> ResolutionEntity:
    return ResolutionEntity(
        external_source_id=external_id,
        aliases=(name,),
        registration_ids=(normalize_identifier(identifier),) if identifier else (),
        country_codes=(country,),
        addresses=(),
        organization_types=("company",),
        source_record_ids=("test-record",),
    )


def test_normalization_and_legal_suffix_handling_are_deterministic() -> None:
    assert normalize_string(" Constructora Ñandutí, S.A. ") == "CONSTRUCTORA NANDUTI S A"
    assert legal_name_key("M/S ABC Construcciones S.A.") == "ABC CONSTRUCCIONES"
    assert legal_name_key("ABC Construcciones SRL") == "ABC CONSTRUCCIONES"
    assert normalize_identifier("800.123-4") == "8001234"


def test_candidates_are_generated_before_pairwise_comparison() -> None:
    result = resolve_organizations(demo_analysis_records())

    assert 0 < result.candidate_pair_count < result.possible_pair_count
    assert len(result.candidates) == result.candidate_pair_count
    assert result.skipped_oversized_blocks == 0


def test_expected_legal_aliases_merge_and_preserve_original_strings() -> None:
    result = resolve_organizations(demo_analysis_records())
    abc_cluster = next(
        cluster for cluster in result.clusters if "supplier-abc-a" in cluster.member_external_ids
    )

    assert abc_cluster.status == "auto_merged"
    assert set(abc_cluster.member_external_ids) == {
        "supplier-abc-a",
        "supplier-abc-b",
        "supplier-abc-c",
    }
    assert set(abc_cluster.aliases) == {
        "ABC CONSTRUCCIONES S.A.",
        "ABC CONSTRUCCIONES SA",
        "M/S ABC CONSTRUCCIONES S.A.",
    }
    assert abc_cluster.canonical_name == "ABC CONSTRUCCIONES SA"


def test_dangerous_similar_names_are_not_false_merged() -> None:
    result = resolve_organizations(demo_analysis_records())
    mapping = result.entity_to_cluster

    assert mapping["supplier-east"] != mapping["supplier-west"]
    assert mapping["supplier-abc-a"] != mapping["supplier-consulting"]
    assert mapping["alternate-bidder-004"] != mapping["alternate-bidder-005"]
    assert any(
        candidate.decision == "manual_review"
        and {candidate.organization_a_external_id, candidate.organization_b_external_id}
        == {"supplier-east", "supplier-west"}
        for candidate in result.manual_review_queue
    )


def test_conflicting_identifiers_are_a_hard_no_match_even_for_exact_names() -> None:
    candidate = score_pair(
        _entity("first", "ABC CONSTRUCCIONES S.A.", identifier="800-1"),
        _entity("second", "ABC CONSTRUCCIONES SA", identifier="800-2"),
        ResolutionConfig(),
    )

    assert candidate.decision == "no_match"
    assert candidate.confidence == 0
    assert candidate.evidence.identifier_conflict is True
    assert "IDENTIFIER_CONFLICT" in candidate.reasons


def test_fuzzy_only_high_similarity_requires_manual_review() -> None:
    candidate = score_pair(
        _entity("east", "CONSTRUCTORA DEL ESTE S.A."),
        _entity("west", "CONSTRUCTORA DEL OESTE S.A."),
        ResolutionConfig(),
    )

    assert candidate.confidence > ResolutionConfig().auto_merge_threshold
    assert candidate.decision == "manual_review"
