import componentArtifact from "../../../artifacts/demo/dma-intelligence-v1/db_anomaly_component_scores.json";
import explanationArtifact from "../../../artifacts/demo/dma-intelligence-v1/db_anomaly_explanations.json";
import scoreArtifact from "../../../artifacts/demo/dma-intelligence-v1/db_reality_gap_scores.json";
import temporalArtifact from "../../../artifacts/demo/dma-intelligence-v1/db_temporal_features.json";
import geometryFixture from "../../../fixtures/demo/project-geometries.json";
import profileFixture from "../../../fixtures/demo/dma-physical-profiles.json";
import projectFixture from "../../../fixtures/demo/projects.json";

import {spatialFixtureRelations} from "./spatial-demo-data";

export const evidenceKeys = ["procurement", "network", "temporal", "physical", "spatial"] as const;
export type EvidenceKey = (typeof evidenceKeys)[number];

export type ChangePoint = {
  date: string;
  magnitude: number;
  meaningful: boolean;
  quality: number;
};

export type SatelliteFrame = {
  date: string;
  activity: number;
  vegetation: number;
  builtSurface: number;
  quality: number;
};

export type InvestigationProject = {
  id: string;
  analysisId: string;
  name: string;
  department: string;
  contractor: string;
  contractValueUsd: number;
  coordinates: [number, number];
  rgs: number;
  status: "low" | "moderate" | "high";
  components: Record<EvidenceKey, number>;
  primaryEvidence: EvidenceKey;
  reason: string;
  scoreId: string;
  scoringVersion: string;
  calculatedAt: string;
  explanations: Array<{
    code: string;
    component: string;
    message: string;
    severity: number;
  }>;
  temporal: {
    administrativeStart: string;
    administrativeEnd: string;
    firstMeaningfulChange: string | null;
    majorChange: string | null;
    stabilization: string | null;
    activityStartOffsetDays: number | null;
    activityMagnitude: number;
    activityDurationDays: number;
    changeDuringExecution: number;
    preStartChange: number;
    changePoints: ChangePoint[];
  };
  satelliteFrames: SatelliteFrame[];
  geometry: unknown;
  location: {
    source: string;
    method: string;
    confidence: "HIGH" | "MEDIUM" | "LOW";
    originalText: string;
    reviewStatus: string;
  };
  overlapEvidence: Array<{
    relatedProjectId: string;
    relatedProjectName: string;
    types: string[];
    metric: string;
  }>;
};

type ScoreRow = {
  id: string;
  score: number;
  scoring_version: string;
  calculated_at: string;
  provenance: {project_external_source_id: string};
};

type ComponentRow = {
  component: EvidenceKey;
  normalized_score: number;
  evidence: {project_external_source_id: string};
};

type ExplanationRow = {
  reality_gap_score_id: string;
  code: string;
  component: string;
  message: string;
  severity: number;
  sort_order: number;
};

type TemporalRow = {
  activity_duration_days: number;
  activity_magnitude: number;
  activity_start_offset_days: number | null;
  change_during_execution: number;
  first_meaningful_change_at: string | null;
  major_change_point_at: string | null;
  pre_start_change: number;
  stabilization_at: string | null;
  provenance: {
    project_external_source_id: string;
    change_points: Array<{
      event_date: string;
      magnitude: number;
      meaningful: boolean;
      quality_score: number;
    }>;
  };
};

type ProjectFixture = {
  projects: Array<{
    id: string;
    name: string;
    department: string;
    contractor: string;
    contractValueUsd: number;
    coordinates: [number, number];
  }>;
};

type GeometryFixture = {
  features: Array<{
    properties: {
      projectId: string;
      geometrySource: string;
      locationMethod: string;
      originalLocationText: string;
      reviewStatus: string;
    };
    geometry: unknown;
  }>;
};

type ProfileFixture = {
  periodOffsetsMonths: number[];
  profiles: Array<{projectId: string; activity: number[]}>;
};

const scoreRows = (scoreArtifact as unknown as {rows: ScoreRow[]}).rows;
const componentRows = (componentArtifact as unknown as {rows: ComponentRow[]}).rows;
const explanationRows = (explanationArtifact as unknown as {rows: ExplanationRow[]}).rows;
const temporalRows = (temporalArtifact as unknown as {rows: TemporalRow[]}).rows;
const projects = (projectFixture as unknown as ProjectFixture).projects;
const geometries = (geometryFixture as unknown as GeometryFixture).features;
const profiles = profileFixture as unknown as ProfileFixture;

const confidenceByMethod: Record<string, "HIGH" | "MEDIUM" | "LOW"> = {
  source_gps: "HIGH",
  surveyed_project_footprint: "HIGH",
  source_digitized_alignment: "MEDIUM",
  source_digitized_footprint: "MEDIUM",
  approximate_corridor: "MEDIUM",
  source_region_boundary: "LOW",
};

const monthLabel = new Intl.DateTimeFormat("en-US", {month: "short", year: "numeric", timeZone: "UTC"});

function addDays(date: string, days: number): string {
  const value = new Date(`${date}T00:00:00Z`);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

function addMonths(date: string, months: number): string {
  const value = new Date(`${date}T00:00:00Z`);
  value.setUTCMonth(value.getUTCMonth() + months);
  return value.toISOString().slice(0, 10);
}

export function formatEvidenceLabel(value: EvidenceKey): string {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

export function formatMonth(date: string): string {
  return monthLabel.format(new Date(`${date}T00:00:00Z`));
}

export function reviewBand(score: number): "low" | "moderate" | "high" {
  if (score >= 70) return "high";
  if (score >= 45) return "moderate";
  return "low";
}

function buildSatelliteFrames(
  temporal: TemporalRow,
  activity: number[],
  offsets: number[],
): SatelliteFrame[] {
  const firstChangeDate = temporal.provenance.change_points[0]?.event_date ?? "2024-01-01";
  const baseDate = addMonths(firstChangeDate, -Math.max(0, offsets[0] ?? 0));
  let cumulative = 0;
  return activity.map((value, index) => {
    cumulative += value;
    return {
      date: addMonths(baseDate, index),
      activity: value,
      vegetation: Math.max(0.12, 0.62 - cumulative * 0.3),
      builtSurface: Math.min(0.72, -0.22 + cumulative * 0.42),
      quality: index % 3 === 1 ? 0.92 : 0.9,
    };
  });
}

function buildInvestigationProject(project: ProjectFixture["projects"][number], index: number): InvestigationProject {
  const analysisId = `analysis-demo-${String(index + 1).padStart(3, "0")}`;
  const score = scoreRows.find((row) => row.provenance.project_external_source_id === analysisId);
  const temporal = temporalRows.find((row) => row.provenance.project_external_source_id === analysisId);
  const profile = profiles.profiles.find((item) => item.projectId === analysisId);
  const geometry = geometries.find((item) => item.properties.projectId === project.id);
  if (!score || !temporal || !profile || !geometry) {
    throw new Error(`Incomplete deterministic investigation bridge for ${project.id}`);
  }

  const components = Object.fromEntries(
    evidenceKeys.map((key) => [
      key,
      componentRows.find(
        (row) => row.evidence.project_external_source_id === analysisId && row.component === key,
      )?.normalized_score ?? 0,
    ]),
  ) as Record<EvidenceKey, number>;
  const primaryEvidence = evidenceKeys.reduce((highest, key) =>
    components[key] > components[highest] ? key : highest,
  );
  const explanations = explanationRows
    .filter((row) => row.reality_gap_score_id === score.id)
    .sort((left, right) => left.sort_order - right.sort_order)
    .map(({code, component, message, severity}) => ({code, component, message, severity}));
  const fallbackReason = `${formatEvidenceLabel(primaryEvidence)} evidence is the strongest review signal in the current versioned analysis.`;
  const administrativeStart = temporal.first_meaningful_change_at && temporal.activity_start_offset_days !== null
    ? addDays(temporal.first_meaningful_change_at, -temporal.activity_start_offset_days)
    : addMonths(temporal.provenance.change_points[0]?.event_date ?? "2024-01-01", 2);
  const administrativeEnd = addDays(administrativeStart, 304);

  const overlapEvidence = spatialFixtureRelations
    .filter((relation) => relation.projectIds.includes(project.id))
    .map((relation) => {
      const relatedProjectId = relation.projectIds.find((id) => id !== project.id) ?? project.id;
      return {
        relatedProjectId,
        relatedProjectName: projects.find((item) => item.id === relatedProjectId)?.name ?? relatedProjectId,
        types: relation.types,
        metric: relation.metric,
      };
    });

  return {
    id: project.id,
    analysisId,
    name: project.name,
    department: project.department,
    contractor: project.contractor,
    contractValueUsd: project.contractValueUsd,
    coordinates: project.coordinates,
    rgs: Math.round(score.score),
    status: reviewBand(score.score),
    components: Object.fromEntries(
      evidenceKeys.map((key) => [key, Math.round(components[key])]),
    ) as Record<EvidenceKey, number>,
    primaryEvidence,
    reason: explanations[0]?.message ?? fallbackReason,
    scoreId: score.id,
    scoringVersion: score.scoring_version,
    calculatedAt: score.calculated_at,
    explanations: explanations.length ? explanations : [{
      code: `${primaryEvidence.toUpperCase()}_EVIDENCE_CONTEXT`,
      component: primaryEvidence,
      message: fallbackReason,
      severity: components[primaryEvidence] / 100,
    }],
    temporal: {
      administrativeStart,
      administrativeEnd,
      firstMeaningfulChange: temporal.first_meaningful_change_at,
      majorChange: temporal.major_change_point_at,
      stabilization: temporal.stabilization_at,
      activityStartOffsetDays: temporal.activity_start_offset_days,
      activityMagnitude: temporal.activity_magnitude,
      activityDurationDays: temporal.activity_duration_days,
      changeDuringExecution: temporal.change_during_execution,
      preStartChange: temporal.pre_start_change,
      changePoints: temporal.provenance.change_points.map((point) => ({
        date: point.event_date,
        magnitude: point.magnitude,
        meaningful: point.meaningful,
        quality: point.quality_score,
      })),
    },
    satelliteFrames: buildSatelliteFrames(temporal, profile.activity, profiles.periodOffsetsMonths),
    geometry: geometry.geometry,
    location: {
      source: geometry.properties.geometrySource,
      method: geometry.properties.locationMethod,
      confidence: confidenceByMethod[geometry.properties.locationMethod] ?? "LOW",
      originalText: geometry.properties.originalLocationText,
      reviewStatus: geometry.properties.reviewStatus,
    },
    overlapEvidence,
  };
}

export const investigationProjects = projects
  .map(buildInvestigationProject)
  .sort((left, right) => right.rgs - left.rgs);

export function getInvestigationProject(id: string): InvestigationProject | undefined {
  return investigationProjects.find((project) => project.id === id);
}

