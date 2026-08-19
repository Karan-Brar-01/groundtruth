"""Versioned models for defensible procurement-network evidence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

NetworkRelationship = Literal["BID_ON", "AWARDED", "ISSUED"]
NetworkNodeType = Literal["organization", "project"]


@dataclass(frozen=True, slots=True)
class NetworkConfig:
    feature_version: str = "network-features-v1"
    pagerank_alpha: float = 0.85
    pagerank_tolerance: float = 1e-10
    pagerank_max_iterations: int = 200
    community_resolution: float = 1.0
    recurring_group_minimum_tenders: int = 2

    def __post_init__(self) -> None:
        if not 0 < self.pagerank_alpha < 1:
            raise ValueError("PageRank alpha must be within (0, 1)")
        if self.pagerank_tolerance <= 0 or self.pagerank_max_iterations < 1:
            raise ValueError("PageRank convergence settings must be positive")
        if self.community_resolution <= 0:
            raise ValueError("Community resolution must be positive")
        if self.recurring_group_minimum_tenders < 2:
            raise ValueError("Recurring groups require at least two joint tender appearances")


@dataclass(frozen=True, slots=True)
class OrganizationProjectEdge:
    edge_id: str
    organization_id: str
    organization_cluster_id: str
    project_id: str
    project_external_source_id: str
    relationship: NetworkRelationship
    feature_version: str
    occurrence_count: int
    evidence: dict[str, object]


@dataclass(frozen=True, slots=True)
class CoBidEdge:
    edge_id: str
    organization_a_id: str
    organization_b_id: str
    cluster_a_id: str
    cluster_b_id: str
    feature_version: str
    tender_count: int
    repeated_count: int
    project_ids: tuple[str, ...]
    project_external_source_ids: tuple[str, ...]
    evidence: dict[str, object]


@dataclass(frozen=True, slots=True)
class GraphFeature:
    feature_id: str
    node_type: NetworkNodeType
    project_id: str | None
    organization_id: str | None
    organization_cluster_id: str | None
    external_source_id: str
    label: str
    feature_version: str
    degree: int
    weighted_degree: float
    pagerank: float
    betweenness: None
    community_id: str | None
    repeated_cobid_count: int | None
    agency_concentration: float | None
    supplier_concentration: float | None
    provenance: dict[str, object]


@dataclass(frozen=True, slots=True)
class RecurringBidderGroup:
    group_id: str
    feature_version: str
    member_count: int
    tender_count: int
    repeated_edge_count: int
    project_ids: tuple[str, ...]
    project_external_source_ids: tuple[str, ...]
    evidence: dict[str, object]


@dataclass(frozen=True, slots=True)
class RecurringBidderGroupMember:
    member_id: str
    group_id: str
    organization_id: str
    organization_cluster_id: str
    label: str
    weighted_degree_within_group: float
    evidence: dict[str, object]


@dataclass(frozen=True, slots=True)
class NetworkAnalysisResult:
    config: NetworkConfig
    resolution_version: str
    organization_project_edges: tuple[OrganizationProjectEdge, ...]
    cobid_edges: tuple[CoBidEdge, ...]
    graph_features: tuple[GraphFeature, ...]
    recurring_groups: tuple[RecurringBidderGroup, ...]
    recurring_group_members: tuple[RecurringBidderGroupMember, ...]
    tender_local_pair_count: int
