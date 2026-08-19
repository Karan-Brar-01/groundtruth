"""Candidate-first, conservative organization resolution."""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations, product

from rapidfuzz import fuzz

from groundtruth_analytics.identifiers import stable_analysis_id
from groundtruth_analytics.normalization import (
    legal_name_key,
    normalize_identifier,
    normalize_string,
)
from groundtruth_analytics.procurement.models import NormalizedProcurement
from groundtruth_analytics.resolution.models import (
    AliasCluster,
    AliasMembership,
    PairEvidence,
    ResolutionCandidate,
    ResolutionConfig,
    ResolutionDecision,
    ResolutionEntity,
    ResolutionResult,
)

_GENERIC_BLOCK_TOKENS = {
    "CONSTRUCTORA",
    "CONSTRUCCIONES",
    "CONSORCIO",
    "EMPRESA",
    "GRUPO",
    "INGENIERIA",
    "SERVICIOS",
}


@dataclass(slots=True)
class _MutableEntity:
    aliases: set[str]
    registration_ids: set[str]
    country_codes: set[str]
    addresses: set[str]
    organization_types: set[str]
    source_record_ids: set[str]


def collect_entities(records: tuple[NormalizedProcurement, ...]) -> tuple[ResolutionEntity, ...]:
    """Collect provider-neutral organization observations without losing aliases."""

    mutable: dict[str, _MutableEntity] = {}
    for record in records:
        for organization in record.organizations:
            item = mutable.setdefault(
                organization.external_source_id,
                _MutableEntity(set(), set(), set(), set(), set(), set()),
            )
            item.aliases.add(organization.canonical_name)
            if organization.registration_id:
                normalized_identifier = normalize_identifier(organization.registration_id)
                if normalized_identifier:
                    item.registration_ids.add(normalized_identifier)
            if organization.country_code:
                item.country_codes.add(organization.country_code.upper())
            if organization.address_text:
                item.addresses.add(organization.address_text)
            item.organization_types.add(organization.organization_type)
            item.source_record_ids.add(record.external_source_id)

    return tuple(
        ResolutionEntity(
            external_source_id=external_id,
            aliases=tuple(sorted(item.aliases)),
            registration_ids=tuple(sorted(item.registration_ids)),
            country_codes=tuple(sorted(item.country_codes)),
            addresses=tuple(sorted(item.addresses)),
            organization_types=tuple(sorted(item.organization_types)),
            source_record_ids=tuple(sorted(item.source_record_ids)),
        )
        for external_id, item in sorted(mutable.items())
    )


def _acronym(tokens: list[str]) -> str:
    return "".join(token[0] for token in tokens if token)


def _candidate_keys(entity: ResolutionEntity, config: ResolutionConfig) -> set[str]:
    keys: set[str] = set()
    for identifier in entity.registration_ids:
        keys.add(f"identifier:{identifier}")
    for alias in entity.aliases:
        core = legal_name_key(alias) or normalize_string(alias)
        tokens = core.split()
        acronym = _acronym(tokens)
        if len(acronym) >= 2:
            keys.add(f"acronym:{acronym}")
        for token in tokens:
            if token in _GENERIC_BLOCK_TOKENS:
                continue
            if len(token) >= 2:
                keys.add(f"token:{token}")
            if len(token) > config.candidate_prefix_length:
                keys.add(f"prefix:{token[: config.candidate_prefix_length]}")
    return keys


def generate_candidates(
    entities: tuple[ResolutionEntity, ...], config: ResolutionConfig
) -> tuple[tuple[tuple[str, str], ...], int]:
    """Block first, then return only pairs eligible for expensive comparison."""

    blocks: dict[str, set[str]] = {}
    for entity in entities:
        for key in _candidate_keys(entity, config):
            blocks.setdefault(key, set()).add(entity.external_source_id)

    pairs: set[tuple[str, str]] = set()
    skipped_oversized = 0
    for members in blocks.values():
        if len(members) > config.max_block_size:
            skipped_oversized += 1
            continue
        for first, second in combinations(sorted(members), 2):
            pairs.add((first, second))
    return tuple(sorted(pairs)), skipped_oversized


def _location_similarity(first: ResolutionEntity, second: ResolutionEntity) -> float | None:
    if not first.addresses or not second.addresses:
        return None
    return max(
        fuzz.ratio(normalize_string(address_a), normalize_string(address_b)) / 100
        for address_a, address_b in product(first.addresses, second.addresses)
    )


def score_pair(
    first: ResolutionEntity,
    second: ResolutionEntity,
    config: ResolutionConfig,
) -> ResolutionCandidate:
    """Score a generated pair with explainable hard stops and deterministic thresholds."""

    identifier_a = set(first.registration_ids)
    identifier_b = set(second.registration_ids)
    identifier_match = bool(identifier_a & identifier_b)
    identifier_conflict = bool(identifier_a and identifier_b and not identifier_match)
    country_a = set(first.country_codes)
    country_b = set(second.country_codes)
    country_conflict = bool(country_a and country_b and not country_a & country_b)

    best: tuple[float, float, str, str, str, str, str, str] | None = None
    for alias_a, alias_b in product(first.aliases, second.aliases):
        normalized_a = normalize_string(alias_a)
        normalized_b = normalize_string(alias_b)
        legal_a = legal_name_key(alias_a) or normalized_a
        legal_b = legal_name_key(alias_b) or normalized_b
        token_similarity = fuzz.token_set_ratio(legal_a, legal_b) / 100
        character_similarity = fuzz.ratio(legal_a, legal_b) / 100
        name_score = (
            config.token_similarity_weight * token_similarity
            + config.character_similarity_weight * character_similarity
        )
        if legal_a == legal_b and legal_a:
            name_score = max(name_score, config.exact_legal_name_score)
        candidate = (
            name_score,
            token_similarity,
            alias_a,
            alias_b,
            normalized_a,
            normalized_b,
            legal_a,
            legal_b,
        )
        if best is None or candidate > best:
            best = candidate
    if best is None:
        raise ValueError("Resolution entities require at least one alias")

    (
        name_score,
        token_similarity,
        alias_a,
        alias_b,
        normalized_a,
        normalized_b,
        legal_a,
        legal_b,
    ) = best
    character_similarity = fuzz.ratio(legal_a, legal_b) / 100
    location_similarity = _location_similarity(first, second)
    numeric_tokens_a = {token for token in legal_a.split() if token.isdigit()}
    numeric_tokens_b = {token for token in legal_b.split() if token.isdigit()}
    distinctive_token_conflict = bool(
        numeric_tokens_a and numeric_tokens_b and not numeric_tokens_a & numeric_tokens_b
    )
    confidence = name_score
    if location_similarity is not None:
        confidence = (
            1 - config.location_weight
        ) * confidence + config.location_weight * location_similarity
    if identifier_match:
        confidence = max(confidence, config.exact_identifier_score)

    minimum_tokens = min(len(legal_a.split()), len(legal_b.split()))
    if minimum_tokens < config.minimum_auto_merge_tokens and not identifier_match:
        confidence = min(confidence, config.auto_merge_threshold - 0.001)

    reasons: list[str] = []
    if identifier_conflict:
        reasons.append("IDENTIFIER_CONFLICT")
    if country_conflict:
        reasons.append("COUNTRY_CONFLICT")
    if distinctive_token_conflict:
        reasons.append("DISTINCTIVE_TOKEN_CONFLICT")
    if identifier_match:
        reasons.append("IDENTIFIER_EXACT")
    if legal_a == legal_b and legal_a:
        reasons.append("LEGAL_NAME_EXACT")
    if token_similarity >= 0.9:
        reasons.append("TOKEN_SIMILARITY_HIGH")
    if character_similarity >= 0.9:
        reasons.append("CHARACTER_SIMILARITY_HIGH")
    if location_similarity is not None and location_similarity >= 0.9:
        reasons.append("LOCATION_SIMILARITY_HIGH")

    decision: ResolutionDecision
    strong_identity_anchor = identifier_match or (legal_a == legal_b and bool(legal_a))
    if identifier_conflict or country_conflict or distinctive_token_conflict:
        decision = "no_match"
        confidence = 0.0
    elif confidence >= config.auto_merge_threshold and strong_identity_anchor:
        decision = "auto_match"
    elif confidence >= config.manual_review_threshold:
        decision = "manual_review"
    else:
        decision = "no_match"

    first_id, second_id = sorted((first.external_source_id, second.external_source_id))
    return ResolutionCandidate(
        candidate_id=str(
            stable_analysis_id("resolution-candidate", config.version, f"{first_id}:{second_id}")
        ),
        organization_a_external_id=first_id,
        organization_b_external_id=second_id,
        confidence=round(confidence, 6),
        decision=decision,
        reasons=tuple(reasons),
        evidence=PairEvidence(
            alias_a=alias_a,
            alias_b=alias_b,
            normalized_a=normalized_a,
            normalized_b=normalized_b,
            legal_key_a=legal_a,
            legal_key_b=legal_b,
            token_similarity=round(token_similarity, 6),
            character_similarity=round(character_similarity, 6),
            location_similarity=(
                round(location_similarity, 6) if location_similarity is not None else None
            ),
            identifier_match=identifier_match,
            identifier_conflict=identifier_conflict,
            country_conflict=country_conflict,
            distinctive_token_conflict=distinctive_token_conflict,
        ),
    )


def _alias_rank(alias: str) -> tuple[int, int, str]:
    normalized_tokens = normalize_string(alias).split()
    legal_tokens = legal_name_key(alias).split()
    wrapper_count = max(0, len(normalized_tokens) - len(legal_tokens))
    return wrapper_count, len(alias), alias


def _canonical_entity(members: tuple[ResolutionEntity, ...]) -> ResolutionEntity:
    return sorted(
        members,
        key=lambda entity: (
            -int(bool(entity.registration_ids)),
            min((_alias_rank(alias) for alias in entity.aliases), default=(999, 999, "")),
            entity.external_source_id,
        ),
    )[0]


def resolve_organizations(
    records: tuple[NormalizedProcurement, ...],
    config: ResolutionConfig | None = None,
) -> ResolutionResult:
    """Resolve aliases conservatively; uncertain pairs remain unmerged for review."""

    selected = config or ResolutionConfig()
    entities = collect_entities(records)
    by_id = {entity.external_source_id: entity for entity in entities}
    generated_pairs, skipped_blocks = generate_candidates(entities, selected)
    candidates = [
        score_pair(by_id[first], by_id[second], selected) for first, second in generated_pairs
    ]

    parent = {entity.external_source_id: entity.external_source_id for entity in entities}
    members = {entity.external_source_id: {entity.external_source_id} for entity in entities}

    def find(item: str) -> str:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(first: str, second: str) -> None:
        root_a = find(first)
        root_b = find(second)
        if root_a == root_b:
            return
        keep, absorb = sorted((root_a, root_b))
        parent[absorb] = keep
        members[keep].update(members.pop(absorb))

    for index in sorted(
        range(len(candidates)),
        key=lambda item: (-candidates[item].confidence, candidates[item].candidate_id),
    ):
        candidate = candidates[index]
        if candidate.decision != "auto_match":
            continue
        root_a = find(candidate.organization_a_external_id)
        root_b = find(candidate.organization_b_external_id)
        if root_a == root_b:
            continue
        cross_pairs = product(sorted(members[root_a]), sorted(members[root_b]))
        coherent = all(
            score_pair(by_id[first], by_id[second], selected).decision == "auto_match"
            for first, second in cross_pairs
        )
        if coherent:
            union(root_a, root_b)
        else:
            candidates[index] = replace(
                candidate,
                decision="manual_review",
                reasons=(*candidate.reasons, "CLUSTER_COHESION_FAILED"),
            )

    clusters: list[AliasCluster] = []
    memberships: list[AliasMembership] = []
    for member_ids in sorted(tuple(sorted(group)) for group in members.values()):
        cluster_entities = tuple(by_id[member_id] for member_id in member_ids)
        canonical = _canonical_entity(cluster_entities)
        canonical_name = sorted(canonical.aliases, key=_alias_rank)[0]
        pair_scores = [
            score_pair(first, second, selected).confidence
            for first, second in combinations(cluster_entities, 2)
        ]
        cluster_confidence = min(pair_scores, default=1.0)
        identity = ":".join(member_ids)
        cluster_id = str(stable_analysis_id("organization-cluster", selected.version, identity))
        all_aliases = tuple(
            sorted({alias for entity in cluster_entities for alias in entity.aliases})
        )
        clusters.append(
            AliasCluster(
                cluster_id=cluster_id,
                canonical_external_id=canonical.external_source_id,
                canonical_name=canonical_name,
                member_external_ids=member_ids,
                aliases=all_aliases,
                confidence=round(cluster_confidence, 6),
                status="auto_merged" if len(member_ids) > 1 else "singleton",
            )
        )
        for entity in cluster_entities:
            member_scores = [
                score_pair(entity, other, selected).confidence
                for other in cluster_entities
                if other.external_source_id != entity.external_source_id
            ]
            membership_confidence = min(member_scores, default=1.0)
            for alias in entity.aliases:
                memberships.append(
                    AliasMembership(
                        cluster_id=cluster_id,
                        organization_external_id=entity.external_source_id,
                        alias=alias,
                        normalized_alias=normalize_string(alias),
                        legal_name_key=legal_name_key(alias),
                        confidence=round(membership_confidence, 6),
                        evidence=(
                            "SOURCE_IDENTITY"
                            if len(member_ids) == 1
                            else "CONSERVATIVE_AUTO_MERGE",
                        ),
                    )
                )

    possible_pairs = len(entities) * (len(entities) - 1) // 2
    return ResolutionResult(
        version=selected.version,
        entities=entities,
        candidates=tuple(sorted(candidates, key=lambda candidate: candidate.candidate_id)),
        clusters=tuple(sorted(clusters, key=lambda cluster: cluster.cluster_id)),
        memberships=tuple(
            sorted(
                memberships,
                key=lambda membership: (
                    membership.cluster_id,
                    membership.organization_external_id,
                    membership.alias,
                ),
            )
        ),
        candidate_pair_count=len(generated_pairs),
        possible_pair_count=possible_pairs,
        skipped_oversized_blocks=skipped_blocks,
    )
