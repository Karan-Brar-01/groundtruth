import {describe, expect, it} from "vitest";

import {DemoProjectRepository} from "./demo-project-repository";

describe("paginated project repository", () => {
  it("filters and paginates on the server-side repository boundary", async () => {
    const repository = new DemoProjectRepository();
    const result = await repository.listProjectPage({search: "Central", risk: "moderate", page: 1, pageSize: 2});
    expect(result.total).toBe(1);
    expect(result.items[0]?.externalSourceId).toBe("demo-py-006");
  });

  it("bounds the lightweight map result geographically", async () => {
    const repository = new DemoProjectRepository();
    const result = await repository.listMapProjects({west: -55, south: -26, east: -54, north: -25}, 10);
    expect(result.map((project) => project.externalSourceId)).toEqual(["demo-py-007"]);
  });
});
