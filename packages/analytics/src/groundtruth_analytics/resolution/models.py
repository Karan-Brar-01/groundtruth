"""Versioned entity-resolution inputs and outputs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ResolutionDecision = Literal["auto_match", "manual_review", "no_match"]
ClusterStatus = Literal["singleton", "auto_merged"]


@dataclass(frozen=True, slots=True)
class ResolutionConfig:
    version: str = "entity-resolution-v1"
    auto_merge_threshold: float = 0.93
    manual_review_threshold: float = 0.75
    exact_legal_name_score: float = 0.96
    exact_identifier_score: float = 0.995
    token_similarity_weight: float = 0.58
    character_similarity_weight: float = 0.42
    location_weight: float = 0.08
    candidate_prefix_length: int = 4
    max_block_size: int = 100
    minimum_auto_merge_tokens: int = 2

    def __post_init__(self) -> None:
        if not 0 <= self.manual_review_threshold < self.auto_merge_threshold <= 1:
            raise ValueError("Resolution thresholds must be ordered within [0, 1]")
        if self.token_similarity_weight + self.character_similarity_weight != 1:
            raise ValueError("Name similarity weights must sum to 1")
        if not 0 <= self.location_weight < 1:
            raise ValueError("Location weight must be within [0, 1)")
        if self.candidate_prefix_length < 2 or self.max_block_size < 2:
            raise ValueError("Candidate-generation configuration is invalid")


@dataclass(frozen=True, slots=True)
class ResolutionEntity:
    external_source_id: str
    aliases: tuple[str, ...]
    registration_ids: tuple[str, ...]
    country_codes: tuple[str, ...]
    addresses: tuple[str, ...]
    organization_types: tuple[str, ...]
    source_record_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PairEvidence:
    alias_a: str
    alias_b: str
    normalized_a: str
    normalized_b: str
    legal_key_a: str
    legal_key_b: str
    token_similarity: float
    character_similarity: float
    location_similarity: float | None
    identifier_match: bool
    identifier_conflict: bool
    country_conflict: bool
    distinctive_token_conflict: bool


@dataclass(frozen=True, slots=True)
class ResolutionCandidate:
    candidate_id: str
    organization_a_external_id: str
    organization_b_external_id: str
    confidence: float
    decision: ResolutionDecision
    reasons: tuple[str, ...]
    evidence: PairEvidence


@dataclass(frozen=True, slots=True)
class AliasCluster:
    cluster_id: str
    canonical_external_id: str
    canonical_name: str
    member_external_ids: tuple[str, ...]
    aliases: tuple[str, ...]
    confidence: float
    status: ClusterStatus


@dataclass(frozen=True, slots=True)
class AliasMembership:
    cluster_id: str
    organization_external_id: str
    alias: str
    normalized_alias: str
    legal_name_key: str
    confidence: float
    evidence: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ResolutionResult:
    version: str
    entities: tuple[ResolutionEntity, ...]
    candidates: tuple[ResolutionCandidate, ...]
    clusters: tuple[AliasCluster, ...]
    memberships: tuple[AliasMembership, ...]
    candidate_pair_count: int
    possible_pair_count: int
    skipped_oversized_blocks: int

    @property
    def manual_review_queue(self) -> tuple[ResolutionCandidate, ...]:
        return tuple(
            candidate for candidate in self.candidates if candidate.decision == "manual_review"
        )

    @property
    def entity_to_cluster(self) -> dict[str, str]:
        return {
            member: cluster.cluster_id
            for cluster in self.clusters
            for member in cluster.member_external_ids
        }
