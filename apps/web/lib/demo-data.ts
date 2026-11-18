import fixture from "../../../fixtures/demo/projects.json";

import type {EvidenceComponents, ProjectSummary, ReviewStatus} from "./data/types";

export type {EvidenceComponents} from "./data/types";

type DemoProjectFixture = {
  id: string;
  name: string;
  department: string;
  contractor: string;
  contractValueUsd: number;
  rgs: number;
  status: ReviewStatus;
  pattern: string;
  coordinates: [number, number];
  components: EvidenceComponents;
  reason: string;
};

export type DemoProject = ProjectSummary & {
  contractValueUsd: number;
  coordinates: [number, number];
};

type DemoFixture = {
  schemaVersion: string;
  generatedAt: string;
  synthetic: true;
  country: string;
  projects: DemoProjectFixture[];
};

const sourceFixture = fixture as unknown as DemoFixture;

export const demoFixture = {
  ...sourceFixture,
  projects: sourceFixture.projects.map(
    (project): DemoProject => ({
      ...project,
      externalSourceId: project.id,
      isSynthetic: true,
    }),
  ),
};

export const rankedProjects = [...demoFixture.projects].sort((left, right) => right.rgs - left.rgs);

export function reviewBand(score: number): "low" | "moderate" | "high" {
  if (score >= 70) return "high";
  if (score >= 45) return "moderate";
  return "low";
}
