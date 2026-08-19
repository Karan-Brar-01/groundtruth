import {describe, expect, it} from "vitest";

import {evidenceKeys, getInvestigationProject, investigationProjects} from "./investigation-data";

describe("investigation data bridge", () => {
  it("joins all mapped projects to versioned DMA scores", () => {
    expect(investigationProjects).toHaveLength(7);
    expect(investigationProjects[0]?.rgs).toBeGreaterThanOrEqual(investigationProjects[1]?.rgs ?? 0);
    expect(investigationProjects.every((project) => project.scoringVersion === "rgs-transparent-ensemble-v1")).toBe(true);
  });

  it("keeps five evidence views separate and produces deterministic detail evidence", () => {
    const project = getInvestigationProject("demo-py-003");
    expect(project).toBeDefined();
    expect(Object.keys(project?.components ?? {})).toEqual([...evidenceKeys]);
    expect(project?.explanations.length).toBeGreaterThan(0);
    expect(project?.satelliteFrames).toHaveLength(10);
    expect(project?.overlapEvidence[0]?.types).toContain("near-duplicate footprint");
  });
});
