import geometryFixture from "../../../fixtures/demo/project-geometries.json";
import projectFixture from "../../../fixtures/demo/projects.json";

export type LocationConfidence = "HIGH" | "MEDIUM" | "LOW";
export type GeometryType = "Point" | "LineString" | "Polygon";

type Position = [number, number];
type FixtureGeometry =
  | {type: "Point"; coordinates: Position}
  | {type: "LineString"; coordinates: Position[]}
  | {type: "Polygon"; coordinates: Position[][]};

type FixtureFeature = {
  type: "Feature";
  id: string;
  properties: {
    projectId: string;
    externalLocationId: string;
    geometrySource: string;
    locationMethod: string;
    originalLocationText: string;
    reviewStatus: "unverified" | "validated" | "rejected" | "manually_corrected";
  };
  geometry: FixtureGeometry;
};

export type SpatialFeature = FixtureFeature & {
  projectName: string;
  confidence: LocationConfidence;
  automaticAnalysisEligible: boolean;
};

export type SpatialFixtureRelation = {
  id: string;
  projectIds: [string, string];
  types: Array<"high overlap" | "near-duplicate footprint" | "repeated corridor" | "nearby project">;
  metric: string;
};

const confidenceByMethod: Record<string, LocationConfidence> = {
  source_gps: "HIGH",
  surveyed_project_footprint: "HIGH",
  source_digitized_alignment: "MEDIUM",
  source_digitized_footprint: "MEDIUM",
  approximate_corridor: "MEDIUM",
  source_region_boundary: "LOW",
};

const source = geometryFixture as unknown as {
  synthetic: true;
  features: FixtureFeature[];
};
const projectNames = new Map(
  projectFixture.projects.map((project) => [project.id, project.name]),
);

export const spatialFeatures: SpatialFeature[] = source.features.map((feature) => {
  const confidence = confidenceByMethod[feature.properties.locationMethod] ?? "LOW";
  return {
    ...feature,
    projectName: projectNames.get(feature.properties.projectId) ?? feature.properties.projectId,
    confidence,
    automaticAnalysisEligible:
      confidence !== "LOW" && feature.properties.reviewStatus !== "rejected",
  };
});

export const spatialFixtureRelations: SpatialFixtureRelation[] = [
  {
    id: "fixture-footprint-overlap",
    projectIds: ["demo-py-003", "demo-py-006"],
    types: ["high overlap", "near-duplicate footprint"],
    metric: "97.7% footprint overlap · 75 m Hausdorff distance",
  },
  {
    id: "fixture-repeated-corridor",
    projectIds: ["demo-py-002", "demo-py-004"],
    types: ["repeated corridor"],
    metric: "73.2% buffered corridor overlap",
  },
  {
    id: "fixture-nearby-projects",
    projectIds: ["demo-py-001", "demo-py-005"],
    types: ["nearby project"],
    metric: "751 m minimum distance",
  },
];

const viewBounds = {
  minimumLongitude: -57.3,
  maximumLongitude: -54.2,
  minimumLatitude: -25.9,
  maximumLatitude: -23.9,
  width: 920,
  height: 390,
  padding: 35,
};

export function projectPosition([longitude, latitude]: Position): Position {
  const usableWidth = viewBounds.width - viewBounds.padding * 2;
  const usableHeight = viewBounds.height - viewBounds.padding * 2;
  const x =
    viewBounds.padding +
    ((longitude - viewBounds.minimumLongitude) /
      (viewBounds.maximumLongitude - viewBounds.minimumLongitude)) *
      usableWidth;
  const y =
    viewBounds.padding +
    ((viewBounds.maximumLatitude - latitude) /
      (viewBounds.maximumLatitude - viewBounds.minimumLatitude)) *
      usableHeight;
  return [Number(x.toFixed(2)), Number(y.toFixed(2))];
}

export function geometryPath(geometry: FixtureGeometry): string | null {
  if (geometry.type === "Point") return null;
  const positions = geometry.type === "Polygon" ? geometry.coordinates[0] : geometry.coordinates;
  const commands = positions.map((position, index) => {
    const [x, y] = projectPosition(position);
    return `${index === 0 ? "M" : "L"} ${x} ${y}`;
  });
  return `${commands.join(" ")}${geometry.type === "Polygon" ? " Z" : ""}`;
}

export function relatedProjectIds(projectId: string): Set<string> {
  const related = new Set([projectId]);
  for (const relation of spatialFixtureRelations) {
    if (relation.projectIds.includes(projectId)) {
      relation.projectIds.forEach((id) => related.add(id));
    }
  }
  return related;
}
