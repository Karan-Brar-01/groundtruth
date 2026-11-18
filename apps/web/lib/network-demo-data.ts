export type NetworkNodeKind = "project" | "supplier" | "bidder" | "agency";
export type NetworkEdgeKind = "bid" | "award" | "issued" | "co-bid";

export interface NetworkNode {
  id: string;
  label: string;
  shortLabel: string;
  kind: NetworkNodeKind;
  x: number;
  y: number;
  degree: number;
  weightedDegree: number;
  pagerank: number;
  community: string | null;
}

export interface NetworkEdge {
  id: string;
  source: string;
  target: string;
  kind: NetworkEdgeKind;
  weight: number;
  projectIds: string[];
  evidence: string;
}

export const networkNodes: NetworkNode[] = [
  {id: "agency-roads", label: "Public Works Department (B&R), Punjab", shortLabel: "PWD B&R", kind: "agency", x: 105, y: 126, degree: 2, weightedDegree: 2, pagerank: 0.061, community: null},
  {id: "project-001", label: "Ludhiana Southern Bypass Package 001", shortLabel: "Package 001", kind: "project", x: 310, y: 78, degree: 3, weightedDegree: 4, pagerank: 0.083, community: null},
  {id: "project-002", label: "Ludhiana Southern Bypass Package 002", shortLabel: "Package 002", kind: "project", x: 310, y: 218, degree: 3, weightedDegree: 4, pagerank: 0.083, community: null},
  {id: "supplier-abc", label: "Malwa Infrastructure Pvt. Ltd.", shortLabel: "Malwa Infra", kind: "supplier", x: 520, y: 78, degree: 2, weightedDegree: 4, pagerank: 0.092, community: "Community 01"},
  {id: "bidder-alpha", label: "Doaba Road Builders", shortLabel: "Doaba Builders", kind: "bidder", x: 520, y: 218, degree: 2, weightedDegree: 2, pagerank: 0.064, community: "Community 01"},
  {id: "project-007", label: "Amritsar Stormwater Drainage Package 007", shortLabel: "Package 007", kind: "project", x: 744, y: 78, degree: 3, weightedDegree: 4, pagerank: 0.081, community: null},
  {id: "project-011", label: "Amritsar Stormwater Drainage Package 011", shortLabel: "Package 011", kind: "project", x: 744, y: 218, degree: 3, weightedDegree: 4, pagerank: 0.081, community: null},
  {id: "supplier-rio", label: "Satluj Engineering Consortium", shortLabel: "Satluj Engg", kind: "supplier", x: 956, y: 78, degree: 2, weightedDegree: 4, pagerank: 0.089, community: "Community 02"},
  {id: "bidder-rio", label: "Majha Construction & Infra Ltd.", shortLabel: "Majha Infra", kind: "bidder", x: 956, y: 218, degree: 2, weightedDegree: 2, pagerank: 0.063, community: "Community 02"},
];

export const networkEdges: NetworkEdge[] = [
  {id: "issued-001", source: "agency-roads", target: "project-001", kind: "issued", weight: 1, projectIds: ["analysis-demo-001"], evidence: "Agency issued this synthetic tender."},
  {id: "issued-002", source: "agency-roads", target: "project-002", kind: "issued", weight: 1, projectIds: ["analysis-demo-002"], evidence: "Agency issued this synthetic tender."},
  {id: "abc-bid-001", source: "supplier-abc", target: "project-001", kind: "bid", weight: 1, projectIds: ["analysis-demo-001"], evidence: "Supplier submitted a bid in this tender."},
  {id: "abc-bid-002", source: "supplier-abc", target: "project-002", kind: "bid", weight: 1, projectIds: ["analysis-demo-002"], evidence: "Supplier submitted a bid in this tender."},
  {id: "abc-award-001", source: "supplier-abc", target: "project-001", kind: "award", weight: 1, projectIds: ["analysis-demo-001"], evidence: "Synthetic award names this supplier."},
  {id: "abc-award-002", source: "supplier-abc", target: "project-002", kind: "award", weight: 1, projectIds: ["analysis-demo-002"], evidence: "Synthetic award names this supplier."},
  {id: "alpha-bid-001", source: "bidder-alpha", target: "project-001", kind: "bid", weight: 1, projectIds: ["analysis-demo-001"], evidence: "Bidder submitted a bid in this tender."},
  {id: "alpha-bid-002", source: "bidder-alpha", target: "project-002", kind: "bid", weight: 1, projectIds: ["analysis-demo-002"], evidence: "Bidder submitted a bid in this tender."},
  {id: "cobid-alpha", source: "supplier-abc", target: "bidder-alpha", kind: "co-bid", weight: 2, projectIds: ["analysis-demo-001", "analysis-demo-002"], evidence: "Observed in the same two synthetic tenders."},
  {id: "rio-bid-007", source: "supplier-rio", target: "project-007", kind: "bid", weight: 1, projectIds: ["analysis-demo-007"], evidence: "Supplier submitted a bid in this tender."},
  {id: "rio-bid-011", source: "supplier-rio", target: "project-011", kind: "bid", weight: 1, projectIds: ["analysis-demo-011"], evidence: "Supplier submitted a bid in this tender."},
  {id: "rio-award-007", source: "supplier-rio", target: "project-007", kind: "award", weight: 1, projectIds: ["analysis-demo-007"], evidence: "Synthetic award names this supplier."},
  {id: "rio-award-011", source: "supplier-rio", target: "project-011", kind: "award", weight: 1, projectIds: ["analysis-demo-011"], evidence: "Synthetic award names this supplier."},
  {id: "rio-partner-007", source: "bidder-rio", target: "project-007", kind: "bid", weight: 1, projectIds: ["analysis-demo-007"], evidence: "Bidder submitted a bid in this tender."},
  {id: "rio-partner-011", source: "bidder-rio", target: "project-011", kind: "bid", weight: 1, projectIds: ["analysis-demo-011"], evidence: "Bidder submitted a bid in this tender."},
  {id: "cobid-rio", source: "supplier-rio", target: "bidder-rio", kind: "co-bid", weight: 2, projectIds: ["analysis-demo-007", "analysis-demo-011"], evidence: "Observed in the same two synthetic tenders."},
];

export function networkViewForSelection(selectedId: string) {
  const edgeIds = new Set(
    networkEdges
      .filter((edge) => edge.source === selectedId || edge.target === selectedId)
      .map((edge) => edge.id),
  );
  const nodeIds = new Set([selectedId]);
  for (const edge of networkEdges) {
    if (edgeIds.has(edge.id)) {
      nodeIds.add(edge.source);
      nodeIds.add(edge.target);
    }
  }
  return {edgeIds, nodeIds};
}
