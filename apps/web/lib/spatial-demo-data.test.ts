import {describe, expect, it} from "vitest";

import {
  geometryPath,
  relatedProjectIds,
  spatialFeatures,
  spatialFixtureRelations,
} from "./spatial-demo-data";

describe("spatial demo fixture", () => {
  it("retains geometry provenance and deterministic confidence", () => {
    expect(spatialFeatures).toHaveLength(7);
    expect(spatialFeatures.filter((feature) => feature.confidence === "HIGH")).toHaveLength(3);
    expect(spatialFeatures.filter((feature) => feature.confidence === "MEDIUM")).toHaveLength(3);
    expect(spatialFeatures.filter((feature) => feature.confidence === "LOW")).toHaveLength(1);
    expect(
      spatialFeatures.every(
        (feature) =>
          feature.geometry &&
          feature.properties.geometrySource &&
          feature.properties.locationMethod &&
          feature.properties.originalLocationText &&
          feature.properties.reviewStatus,
      ),
    ).toBe(true);
  });

  it("keeps coarse administrative geometry out of automatic analysis", () => {
    const low = spatialFeatures.find((feature) => feature.confidence === "LOW");

    expect(low?.properties.locationMethod).toBe("source_region_boundary");
    expect(low?.automaticAnalysisEligible).toBe(false);
  });

  it("creates renderable paths and traceable fixture relations", () => {
    const line = spatialFeatures.find((feature) => feature.geometry.type === "LineString");
    const polygon = spatialFeatures.find((feature) => feature.geometry.type === "Polygon");
    const projectIds = new Set(spatialFeatures.map((feature) => feature.properties.projectId));

    expect(line && geometryPath(line.geometry)).toMatch(/^M /);
    expect(polygon && geometryPath(polygon.geometry)).toMatch(/ Z$/);
    expect(
      spatialFixtureRelations.every((relation) =>
        relation.projectIds.every((projectId) => projectIds.has(projectId)),
      ),
    ).toBe(true);
    expect(relatedProjectIds("demo-py-003").has("demo-py-006")).toBe(true);
  });
});
