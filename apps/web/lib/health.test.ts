import {describe, expect, it} from "vitest";

import {buildHealthStatus} from "./health";

describe("health status", () => {
  it("defaults to a credential-free healthy demo mode", () => {
    expect(buildHealthStatus({})).toEqual({
      status: "ok",
      service: "groundtruth-web",
      mode: "demo",
      checks: {fixture: "ok", database: "not-required"},
      demo: {synthetic: true, projects: 7, schemaVersion: "1.0.0"},
    });
  });

  it("reports missing database configuration outside demo mode", () => {
    expect(buildHealthStatus({DEMO_MODE: "false"}).checks.database).toBe("not-configured");
  });
});

