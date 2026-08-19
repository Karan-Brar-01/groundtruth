import {describe, expect, it} from "vitest";

import {demoFixture, rankedProjects, reviewBand} from "./demo-data";

describe("demo fixture", () => {
  it("is synthetic, deterministic, and covers the required evidence patterns", () => {
    expect(demoFixture.synthetic).toBe(true);
    expect(demoFixture.generatedAt).toBe("2026-01-15T00:00:00.000Z");
    expect(demoFixture.projects).toHaveLength(7);
    expect(new Set(demoFixture.projects.map((project) => project.pattern))).toEqual(
      new Set([
        "low-risk",
        "procurement-anomaly",
        "network-anomaly",
        "temporal-anomaly",
        "satellite-mismatch",
        "geographic-overlap",
        "multi-view-high-rgs",
      ]),
    );
    expect(rankedProjects[0]?.id).toBe("demo-py-007");
  });

  it("maps scores to stable review bands", () => {
    expect(reviewBand(18)).toBe("low");
    expect(reviewBand(57)).toBe("moderate");
    expect(reviewBand(89)).toBe("high");
  });
});

