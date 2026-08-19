import {describe, expect, it} from "vitest";

import {networkEdges, networkNodes, networkViewForSelection} from "./network-demo-data";

describe("network prototype fixture", () => {
  it("uses valid references and stable unique identifiers", () => {
    const nodeIds = new Set(networkNodes.map((node) => node.id));
    const edgeIds = new Set(networkEdges.map((edge) => edge.id));

    expect(nodeIds.size).toBe(networkNodes.length);
    expect(edgeIds.size).toBe(networkEdges.length);
    expect(networkEdges.every((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target))).toBe(true);
  });

  it("retains exact project evidence for repeated same-tender edges", () => {
    const repeated = networkEdges.filter((edge) => edge.kind === "co-bid");

    expect(repeated).toHaveLength(2);
    expect(repeated.every((edge) => edge.weight === 2 && edge.projectIds.length === 2)).toBe(true);
  });

  it("builds a one-hop selected investigation view", () => {
    const view = networkViewForSelection("supplier-abc");

    expect(view.nodeIds.has("supplier-abc")).toBe(true);
    expect(view.nodeIds.has("project-001")).toBe(true);
    expect(view.nodeIds.has("bidder-alpha")).toBe(true);
    expect(view.nodeIds.has("supplier-rio")).toBe(false);
  });
});
