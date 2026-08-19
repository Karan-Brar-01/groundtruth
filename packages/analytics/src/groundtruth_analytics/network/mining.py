"""Sparse, evidence-preserving procurement network mining."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations

import networkx as nx  # type: ignore[import-untyped]

from groundtruth_analytics.identifiers import stable_analysis_id, stable_provider_id
from groundtruth_analytics.network.models import (
    CoBidEdge,
    GraphFeature,
    NetworkAnalysisResult,
    NetworkConfig,
    OrganizationProjectEdge,
    RecurringBidderGroup,
    RecurringBidderGroupMember,
)
from groundtruth_analytics.procurement.models import NormalizedProcurement
from groundtruth_analytics.resolution.models import ResolutionResult
from groundtruth_analytics.resolution.pipeline import resolve_organizations


@dataclass(slots=True)
class _RelationshipEvidence:
    source_ids: set[str] = field(default_factory=set)
    payload_hashes: set[str] = field(default_factory=set)


@dataclass(frozen=True, slots=True)
class _OrganizationIdentity:
    cluster_id: str
    canonical_external_id: str
    organization_id: str
    label: str


def _hhi(counts: Counter[str]) -> float | None:
    total = sum(counts.values())
    if total == 0:
        return None
    return sum((count / total) ** 2 for count in counts.values())


def _identities(
    records: tuple[NormalizedProcurement, ...], resolution: ResolutionResult
) -> tuple[dict[str, str], dict[str, _OrganizationIdentity]]:
    external_to_cluster = dict(resolution.entity_to_cluster)
    identities = {
        cluster.cluster_id: _OrganizationIdentity(
            cluster_id=cluster.cluster_id,
            canonical_external_id=cluster.canonical_external_id,
            organization_id=str(
                stable_provider_id("organization", cluster.canonical_external_id)
            ),
            label=cluster.canonical_name,
        )
        for cluster in resolution.clusters
    }
    names = {
        organization.external_source_id: organization.canonical_name
        for record in records
        for organization in record.organizations
    }
    referenced = {
        external_id
        for record in records
        for external_id in (
            *((record.buyer_id,) if record.buyer_id else ()),
            *(bidder for bid in record.bids for bidder in bid.bidder_ids),
            *(supplier for award in record.awards for supplier in award.supplier_ids),
        )
    }
    for external_id in sorted(referenced):
        if external_id in external_to_cluster:
            continue
        cluster_id = str(
            stable_analysis_id("organization-cluster", resolution.version, external_id)
        )
        external_to_cluster[external_id] = cluster_id
        identities[cluster_id] = _OrganizationIdentity(
            cluster_id=cluster_id,
            canonical_external_id=external_id,
            organization_id=str(stable_provider_id("organization", external_id)),
            label=names.get(external_id, external_id),
        )
    return external_to_cluster, identities


def analyze_network(
    records: tuple[NormalizedProcurement, ...],
    config: NetworkConfig | None = None,
    resolution: ResolutionResult | None = None,
) -> NetworkAnalysisResult:
    """Build sparse tender-local graphs and compute traceable descriptive features."""

    selected = config or NetworkConfig()
    resolved = resolution or resolve_organizations(records)
    external_to_cluster, identities = _identities(records, resolved)

    relationship_evidence: dict[
        tuple[str, str, str], _RelationshipEvidence
    ] = defaultdict(_RelationshipEvidence)
    cobid_projects: dict[tuple[str, str], set[str]] = defaultdict(set)
    supplier_agencies: dict[str, Counter[str]] = defaultdict(Counter)
    agency_suppliers: dict[str, Counter[str]] = defaultdict(Counter)
    project_bidders: dict[str, set[str]] = {}
    project_buyer: dict[str, str] = {}
    tender_local_pair_count = 0

    for record in sorted(records, key=lambda item: item.external_source_id):
        project_external_id = record.external_source_id
        if record.buyer_id:
            buyer = external_to_cluster[record.buyer_id]
            project_buyer[project_external_id] = buyer
            evidence = relationship_evidence[(buyer, project_external_id, "ISSUED")]
            evidence.source_ids.add(project_external_id)
            evidence.payload_hashes.add(record.provenance.payload_hash)

        bidders = {
            external_to_cluster[bidder_id]
            for bid in record.bids
            for bidder_id in bid.bidder_ids
        }
        project_bidders[project_external_id] = bidders
        bid_ids_by_bidder: dict[str, set[str]] = defaultdict(set)
        for bid in record.bids:
            for bidder_id in bid.bidder_ids:
                bid_ids_by_bidder[external_to_cluster[bidder_id]].add(bid.external_source_id)
        for bidder, source_ids in bid_ids_by_bidder.items():
            evidence = relationship_evidence[(bidder, project_external_id, "BID_ON")]
            evidence.source_ids.update(source_ids)
            evidence.payload_hashes.add(record.provenance.payload_hash)

        for first, second in combinations(sorted(bidders), 2):
            cobid_projects[(first, second)].add(project_external_id)
            tender_local_pair_count += 1

        suppliers = {
            external_to_cluster[supplier_id]
            for award in record.awards
            for supplier_id in award.supplier_ids
        }
        award_ids_by_supplier: dict[str, set[str]] = defaultdict(set)
        for award in record.awards:
            for supplier_id in award.supplier_ids:
                award_ids_by_supplier[external_to_cluster[supplier_id]].add(
                    award.external_source_id
                )
        for supplier, source_ids in award_ids_by_supplier.items():
            evidence = relationship_evidence[(supplier, project_external_id, "AWARDED")]
            evidence.source_ids.update(source_ids)
            evidence.payload_hashes.add(record.provenance.payload_hash)
        if record.buyer_id:
            buyer = external_to_cluster[record.buyer_id]
            for supplier in suppliers:
                supplier_agencies[supplier][buyer] += 1
                agency_suppliers[buyer][supplier] += 1

    organization_project_edges: list[OrganizationProjectEdge] = []
    evidence_graph = nx.Graph()
    for (cluster_id, project_external_id, relationship), evidence in sorted(
        relationship_evidence.items()
    ):
        identity = identities[cluster_id]
        project_id = str(stable_provider_id("project", project_external_id))
        edge_identity = f"{cluster_id}:{project_external_id}:{relationship}"
        organization_project_edges.append(
            OrganizationProjectEdge(
                edge_id=str(
                    stable_analysis_id(
                        "organization-project-edge", selected.feature_version, edge_identity
                    )
                ),
                organization_id=identity.organization_id,
                organization_cluster_id=cluster_id,
                project_id=project_id,
                project_external_source_id=project_external_id,
                relationship=relationship,  # type: ignore[arg-type]
                feature_version=selected.feature_version,
                occurrence_count=len(evidence.source_ids),
                evidence={
                    "source_ids": tuple(sorted(evidence.source_ids)),
                    "source_payload_hashes": tuple(sorted(evidence.payload_hashes)),
                },
            )
        )
        organization_node = f"organization:{cluster_id}"
        project_node = f"project:{project_external_id}"
        evidence_graph.add_node(organization_node, node_type="organization")
        evidence_graph.add_node(project_node, node_type="project")
        if evidence_graph.has_edge(organization_node, project_node):
            evidence_graph[organization_node][project_node]["weight"] += 1.0
        else:
            evidence_graph.add_edge(organization_node, project_node, weight=1.0)

    cobid_graph = nx.Graph()
    for bidders in project_bidders.values():
        cobid_graph.add_nodes_from(sorted(bidders))
    cobid_edges: list[CoBidEdge] = []
    for (first, second), external_project_ids in sorted(cobid_projects.items()):
        count = len(external_project_ids)
        project_ids = tuple(
            str(stable_provider_id("project", external_id))
            for external_id in sorted(external_project_ids)
        )
        edge_id = str(
            stable_analysis_id(
                "organization-cobid-edge", selected.feature_version, f"{first}:{second}"
            )
        )
        cobid_graph.add_edge(first, second, weight=float(count), edge_id=edge_id)
        cobid_edges.append(
            CoBidEdge(
                edge_id=edge_id,
                organization_a_id=identities[first].organization_id,
                organization_b_id=identities[second].organization_id,
                cluster_a_id=first,
                cluster_b_id=second,
                feature_version=selected.feature_version,
                tender_count=count,
                repeated_count=max(0, count - 1),
                project_ids=project_ids,
                project_external_source_ids=tuple(sorted(external_project_ids)),
                evidence={
                    "measure": "same_tender_appearance_count",
                    "pair_generated_within_each_tender": True,
                },
            )
        )

    community_by_cluster: dict[str, str] = {}
    if cobid_graph.number_of_edges() > 0:
        communities = nx.community.greedy_modularity_communities(
            cobid_graph, weight="weight", resolution=selected.community_resolution
        )
    else:
        communities = tuple(frozenset((node,)) for node in sorted(cobid_graph.nodes))
    ordered_communities = sorted((tuple(sorted(items)) for items in communities), key=lambda x: x)
    for members in ordered_communities:
        community_id = str(
            stable_analysis_id(
                "cobid-community", selected.feature_version, ":".join(members)
            )
        )
        for member in members:
            community_by_cluster[member] = community_id

    pagerank = (
        nx.pagerank(
            evidence_graph,
            alpha=selected.pagerank_alpha,
            tol=selected.pagerank_tolerance,
            max_iter=selected.pagerank_max_iterations,
            weight="weight",
        )
        if evidence_graph.number_of_nodes()
        else {}
    )
    repeated_by_cluster: Counter[str] = Counter()
    for edge in cobid_edges:
        repeated_by_cluster[edge.cluster_a_id] += edge.repeated_count
        repeated_by_cluster[edge.cluster_b_id] += edge.repeated_count

    graph_features: list[GraphFeature] = []
    for node, attributes in sorted(evidence_graph.nodes(data=True)):
        degree = int(evidence_graph.degree(node))
        weighted_degree = float(evidence_graph.degree(node, weight="weight"))
        if attributes["node_type"] == "organization":
            cluster_id = node.removeprefix("organization:")
            identity = identities[cluster_id]
            agency_concentration = None
            supplier_counts = supplier_agencies.get(cluster_id)
            if supplier_counts:
                total = sum(supplier_counts.values())
                agency_concentration = max(supplier_counts.values()) / total
            supplier_concentration = _hhi(agency_suppliers.get(cluster_id, Counter()))
            graph_features.append(
                GraphFeature(
                    feature_id=str(
                        stable_analysis_id(
                            "graph-feature", selected.feature_version, node
                        )
                    ),
                    node_type="organization",
                    project_id=None,
                    organization_id=identity.organization_id,
                    organization_cluster_id=cluster_id,
                    external_source_id=identity.canonical_external_id,
                    label=identity.label,
                    feature_version=selected.feature_version,
                    degree=degree,
                    weighted_degree=round(weighted_degree, 6),
                    pagerank=round(float(pagerank[node]), 12),
                    betweenness=None,
                    community_id=community_by_cluster.get(cluster_id),
                    repeated_cobid_count=repeated_by_cluster[cluster_id],
                    agency_concentration=(
                        round(agency_concentration, 6)
                        if agency_concentration is not None
                        else None
                    ),
                    supplier_concentration=(
                        round(supplier_concentration, 6)
                        if supplier_concentration is not None
                        else None
                    ),
                    provenance={
                        "graph": "organization_project_evidence",
                        "community_graph": "weighted_cobid",
                        "resolution_version": resolved.version,
                        "betweenness_computed": False,
                    },
                )
            )
            continue

        external_project_id = node.removeprefix("project:")
        project_buyer_id = project_buyer.get(external_project_id)
        repeated_pairs = sum(
            max(0, len(cobid_projects[pair]) - 1)
            for pair in combinations(sorted(project_bidders.get(external_project_id, set())), 2)
        )
        project_id = str(stable_provider_id("project", external_project_id))
        graph_features.append(
            GraphFeature(
                feature_id=str(
                    stable_analysis_id("graph-feature", selected.feature_version, node)
                ),
                node_type="project",
                project_id=project_id,
                organization_id=None,
                organization_cluster_id=None,
                external_source_id=external_project_id,
                label=next(
                    record.title
                    for record in records
                    if record.external_source_id == external_project_id
                ),
                feature_version=selected.feature_version,
                degree=degree,
                weighted_degree=round(weighted_degree, 6),
                pagerank=round(float(pagerank[node]), 12),
                betweenness=None,
                community_id=None,
                repeated_cobid_count=repeated_pairs,
                agency_concentration=None,
                supplier_concentration=(
                    round(value, 6)
                    if project_buyer_id is not None
                    and (value := _hhi(agency_suppliers[project_buyer_id])) is not None
                    else None
                ),
                provenance={
                    "graph": "organization_project_evidence",
                    "source_record_id": external_project_id,
                    "resolution_version": resolved.version,
                    "betweenness_computed": False,
                },
            )
        )

    repeated_graph = nx.Graph(
        (edge.cluster_a_id, edge.cluster_b_id, {"weight": float(edge.tender_count)})
        for edge in cobid_edges
        if edge.tender_count >= selected.recurring_group_minimum_tenders
    )
    recurring_groups: list[RecurringBidderGroup] = []
    recurring_members: list[RecurringBidderGroupMember] = []
    cobid_by_pair = {
        (edge.cluster_a_id, edge.cluster_b_id): edge for edge in cobid_edges
    }
    components = sorted(
        (tuple(sorted(component)) for component in nx.connected_components(repeated_graph)),
        key=lambda component: component,
    )
    for component in components:
        subgraph = repeated_graph.subgraph(component)
        group_edges = [
            cobid_by_pair[tuple(sorted((first, second)))]
            for first, second in subgraph.edges
        ]
        external_projects = tuple(
            sorted(
                {
                    project
                    for edge in group_edges
                    for project in edge.project_external_source_ids
                }
            )
        )
        group_id = str(
            stable_analysis_id(
                "recurring-bidder-group", selected.feature_version, ":".join(component)
            )
        )
        recurring_groups.append(
            RecurringBidderGroup(
                group_id=group_id,
                feature_version=selected.feature_version,
                member_count=len(component),
                tender_count=len(external_projects),
                repeated_edge_count=len(group_edges),
                project_ids=tuple(
                    str(stable_provider_id("project", project))
                    for project in external_projects
                ),
                project_external_source_ids=external_projects,
                evidence={
                    "criterion": "connected_by_repeated_same_tender_appearances",
                    "minimum_tenders": selected.recurring_group_minimum_tenders,
                    "edge_ids": tuple(sorted(edge.edge_id for edge in group_edges)),
                },
            )
        )
        for member in component:
            identity = identities[member]
            recurring_members.append(
                RecurringBidderGroupMember(
                    member_id=str(
                        stable_analysis_id(
                            "recurring-bidder-group-member",
                            selected.feature_version,
                            f"{group_id}:{member}",
                        )
                    ),
                    group_id=group_id,
                    organization_id=identity.organization_id,
                    organization_cluster_id=member,
                    label=identity.label,
                    weighted_degree_within_group=round(
                        float(subgraph.degree(member, weight="weight")), 6
                    ),
                    evidence={"role": "observed_bidder"},
                )
            )

    return NetworkAnalysisResult(
        config=selected,
        resolution_version=resolved.version,
        organization_project_edges=tuple(organization_project_edges),
        cobid_edges=tuple(cobid_edges),
        graph_features=tuple(graph_features),
        recurring_groups=tuple(recurring_groups),
        recurring_group_members=tuple(recurring_members),
        tender_local_pair_count=tender_local_pair_count,
    )
